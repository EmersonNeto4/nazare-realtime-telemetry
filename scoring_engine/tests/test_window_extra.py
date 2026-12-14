"""Testes nossos do WindowAggregator (issue #2, DDR D3 e D12): casos que os testes públicos não cobrem.

Correr a partir da pasta scoring_engine:   py -m unittest discover -s tests -k Window -v
"""
import itertools
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("ENGINE_DIR", str(HERE.parent)))

from core import WindowAggregator   # noqa: E402

T = 1_800_000_000_000              # múltiplo de 30 000 ms, como o início de uma heat


def add(w, a, ts, src=None, speed=40.0, hr=120.0, acc=1.0):
    return w.add(a, ts, speed, hr, acc, src=src)


class WindowExtraTests(unittest.TestCase):
    def test_negative_timestamp_aligns_to_epoch(self):
        w = WindowAggregator()
        self.assertEqual(add(w, "a01", -1), "ok")            # slot 59 da janela [-30000, 0)
        self.assertEqual(add(w, "a01", -30_000), "ok")       # slot 0 da mesma janela
        (row,) = w.pop_closed(flush=True)
        self.assertEqual((row["window_start"], row["window_end"], row["count"]), (-30_000, 0, 2))
        self.assertEqual(int(row["mask"], 16), (1 << 59) | 1)

    def test_empty_row_only_for_silent_athlete_inside_heat(self):
        w = WindowAggregator(expected=["a01", "a02"], empty_until=T + 60_000)
        w.empty_from = T
        for ts in (T, T + 30_000, T + 60_000):               # a01 envia nas 3 janelas (a última é depois da heat)
            add(w, "a01", ts)
        add(w, "a02", T)                                     # a02 cala-se depois da primeira janela
        w.advance_watermark(T + 60_000 + 50_000)
        rows = w.pop_closed()
        self.assertEqual([(r["window_start"] - T, r["athlete_id"], r["count"]) for r in rows],
                         [(0, "a01", 1), (0, "a02", 1), (30_000, "a01", 1), (30_000, "a02", 0), (60_000, "a01", 1)])
        empty = rows[3]
        self.assertEqual((empty["mask"], empty["speed_mean"], empty["hr_max"]), ("0", None, None))
        w.advance_watermark(T + 500_000)
        self.assertEqual(w.pop_closed(), [])                 # nada é emitido duas vezes nem fora da heat

    def test_restore_closed_tells_dup_from_late(self):
        w = WindowAggregator()
        w.restore_closed("a01", T, "5")                      # 0b101: slots 0 e 2 tinham sido contados
        self.assertEqual(add(w, "a01", T), "dup")
        self.assertEqual(add(w, "a01", T + 1_000), "dup")
        self.assertEqual(add(w, "a01", T + 500), "late")     # slot 1 nunca foi contado

    def test_restored_empty_window_is_not_emitted_again(self):
        w = WindowAggregator(expected=["a01"], empty_until=T + 30_000)
        w.empty_from = T
        w.restore_closed("a01", T, "0")
        w.advance_watermark(T + 50_000)
        self.assertEqual(w.pop_closed(), [])

    def test_low_water_with_several_windows_in_one_partition(self):
        w = WindowAggregator()
        add(w, "a01", T, src=(0, 10))
        add(w, "a02", T, src=(0, 5))
        add(w, "a01", T + 30_000, src=(0, 20))
        self.assertEqual(w.low_water({0: 30}), {0: 5})
        w.advance_watermark(T + 50_000)                      # fecham as duas janelas que começam em T
        w.pop_closed()
        self.assertEqual(w.low_water({0: 30}), {0: 20})
        w.advance_watermark(T + 80_000)
        w.pop_closed()
        self.assertEqual(w.low_water({0: 30}), {0: 30})

    def test_duplicate_after_watermark_passed_is_dup_not_late(self):
        w = WindowAggregator()
        self.assertEqual(add(w, "a01", T), "ok")
        w.advance_watermark(T + 60_000)                      # janela já fechável, mas ainda não emitida
        self.assertEqual(add(w, "a01", T), "dup")

    def test_mean_does_not_depend_on_arrival_order(self):
        speeds = [0.1, 0.2, 0.3, 10.07, 33.33, 1.01]
        means = set()
        for perm in itertools.permutations(range(len(speeds))):
            w = WindowAggregator()
            for slot in perm:
                add(w, "a01", T + slot * 500, speed=speeds[slot])
            (row,) = w.pop_closed(flush=True)
            means.add(row["speed_mean"])
        self.assertEqual(len(means), 1)                      # 720 ordens, exatamente o mesmo valor
        # O problema que a aritmética inteira evita: em float, a soma depende da ordem.
        self.assertNotEqual((0.1 + 0.2) + 0.3, 0.1 + (0.2 + 0.3))


if __name__ == "__main__":
    unittest.main()
