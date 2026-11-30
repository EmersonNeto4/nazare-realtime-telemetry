"""Testes nossos do Engine (issue #3, DDR D4 e D6): o relógio, as saídas e o commit, mensagem a mensagem.

Os testes públicos de ponta a ponta correm uma bateria inteira; estes isolam cada regra num exemplo pequeno.
Correr a partir da pasta scoring_engine:   py -m unittest discover -s tests -k Engine -v
"""
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("ENGINE_DIR", str(HERE.parent)))

from engine import Engine   # noqa: E402

T = 1_800_000_000_000              # múltiplo de 30 000 ms, como o início de uma heat
OUT = {"leaderboard": "lb", "windows": "win", "late": "late"}


def engine(*sources):
    eng = Engine(OUT)
    for kind, p in sources:
        eng.add_source(kind, p)
    return eng


def tel(eng, p, off, a, ts):
    return eng.handle("telemetry", p, off, a, {"athlete_id": a, "heat_id": "H1", "ts": ts, "phase": "ride",
                                               "speed_kmh": 40.0, "hr_bpm": 120.0, "accel_g": 1.0})


def buoy(eng, off, ts):
    return eng.handle("buoy", 0, off, "b01", {"buoy_id": "b01", "ts": ts, "hs_m": 6.0})


def heat_start(eng, athletes, end):
    return eng.handle("control", 0, 0, "H1", {"event": "heat_start", "ts": T, "heat_id": "H1",
                                              "heat_end_ts": end, "athletes": athletes})


def ride(eng, off, a, ride_id, rev, score, status="valid"):
    return eng.handle("ride", 0, off, a, {"event": "ride_scored", "ts": T + 60_000, "heat_id": "H1",
                                          "athlete_id": a, "ride_id": ride_id, "rev": rev, "status": status,
                                          "score_x10": score, "wave_height_m": 15.0})


def keys(out, topic):
    return [k for t, k, _ in out if t == topic]


class EngineExtraTests(unittest.TestCase):
    def test_partition_without_records_holds_the_clock(self):
        # Decisão 2a: logo depois de um restart, um tapete com atraso ainda não tem "maior ts". Não pode ser ignorado,
        # senão o mínimo dos outros salta em frente (o problema do máximo).
        eng = engine(("telemetry", 0), ("telemetry", 1))
        tel(eng, 0, 0, "a01", T)
        out = tel(eng, 0, 1, "a01", T + 60_000)
        self.assertIsNone(eng.win.watermark)
        self.assertEqual(keys(out, "win"), [])
        out = tel(eng, 1, 0, "a02", T + 55_000)              # o P1 entrega: relógio = min(60 s, 55 s) = 55 s
        self.assertEqual(eng.win.watermark, T + 55_000)
        self.assertEqual(keys(out, "win"), [f"a01|{T}"])     # [T, T+30 s) fecha aos 50 s

    def test_idle_partition_releases_the_clock(self):
        eng = engine(("telemetry", 0), ("telemetry", 1))
        tel(eng, 0, 0, "a01", T)
        tel(eng, 1, 0, "a02", T)
        tel(eng, 0, 1, "a01", T + 60_000)
        self.assertEqual(eng.win.watermark, T)               # o P1 parado segura o mínimo
        out = eng.set_idle("telemetry", 1, True)             # idle: deixa de contar
        self.assertEqual(eng.win.watermark, T + 60_000)
        self.assertEqual(keys(out, "win"), [f"a01|{T}", f"a02|{T}"])

    def test_clock_never_moves_back_when_partition_returns(self):
        eng = engine(("telemetry", 0), ("telemetry", 1))
        tel(eng, 0, 0, "a01", T)
        tel(eng, 1, 0, "a02", T)
        tel(eng, 0, 1, "a01", T + 60_000)
        eng.set_idle("telemetry", 1, True)
        eng.set_idle("telemetry", 1, False)                  # volta com maior ts = T: o mínimo seria T
        self.assertEqual(eng.win.watermark, T + 60_000)      # ... mas o relógio não recua
        out = tel(eng, 1, 1, "a02", T + 1_000)               # janela de a02 já fechada, slot 2 nunca contado
        self.assertEqual(out, [("late", f"a02|{T + 1_000}",
                                {"heat_id": "H1", "athlete_id": "a02", "ts": T + 1_000, "reason": "late"})])
        self.assertEqual(eng.stats["late"], 1)

    def test_all_sources_idle_keeps_the_clock(self):
        eng = engine(("telemetry", 0))
        tel(eng, 0, 0, "a01", T + 10_000)
        eng.set_idle("telemetry", 0, True)                   # decisão 2b: o mínimo de nada não existe
        self.assertEqual(eng.win.watermark, T + 10_000)

    def test_buoy_closes_the_last_windows(self):
        eng = engine(("telemetry", 0), ("buoy", 0))
        heat_start(eng, ["a01"], T + 30_000)
        tel(eng, 0, 0, "a01", T + 29_500)                    # última leitura da heat
        buoy(eng, 0, T + 29_000)
        out = eng.set_idle("telemetry", 0, True)             # os atletas pararam
        self.assertEqual(keys(out, "win"), [])               # relógio = 29 s (boia): ainda não
        out = buoy(eng, 1, T + 50_000)                       # só a boia continua a andar
        self.assertEqual(keys(out, "win"), [f"a01|{T}"])

    def test_heat_id_and_keys_on_every_output(self):
        eng = engine(("telemetry", 0))
        out = heat_start(eng, ["a01", "a02"], T + 30_000)
        self.assertEqual([(k, v["heat_id"], v["rank"]) for _, k, v in out], [("a01", "H1", 1), ("a02", "H1", 2)])
        tel(eng, 0, 0, "a01", T)
        out = tel(eng, 0, 1, "a01", T + 50_000)              # fecha [T, T+30 s): a01 com dados, a02 vazio
        rows = {k: v for t, k, v in out if t == "win"}
        self.assertEqual(sorted(rows), [f"a01|{T}", f"a02|{T}"])
        self.assertEqual({v["heat_id"] for v in rows.values()}, {"H1"})
        self.assertEqual((rows[f"a02|{T}"]["count"], rows[f"a02|{T}"]["mask"]), (0, "0"))
        self.assertEqual(list(rows[f"a01|{T}"]),             # campos e ordem da secção 4.3
                         ["heat_id", "athlete_id", "window_start", "window_end", "count", "speed_mean", "speed_max",
                          "hr_mean", "hr_max", "accel_max", "mask"])

    def test_leaderboard_publishes_only_changed_rows(self):
        eng = engine()
        self.assertEqual(keys(heat_start(eng, ["a01", "a02", "a03"], T + 600_000), "lb"), ["a01", "a02", "a03"])
        self.assertEqual(keys(ride(eng, 0, "a01", "a01-R1", 1, 50), "lb"), ["a01"])   # só a a01 mudou
        self.assertEqual(keys(ride(eng, 1, "a02", "a02-R1", 1, 60), "lb"), ["a02", "a01"])  # trocam de lugar
        self.assertEqual(ride(eng, 1, "a02", "a02-R1", 1, 60), [])                      # duplicado: nada
        self.assertEqual((eng.stats["ride_applied"], eng.stats["ride_ignored"]), (2, 1))
        out = ride(eng, 2, "a02", "a02-R1", 2, 0, status="void")                         # anulada: a02 cai
        self.assertEqual([(k, v["rank"], v["total_x10"]) for _, k, v in out], [("a01", 1, 50), ("a02", 2, 0)])

    def test_restored_window_and_low_water_commit(self):
        eng = engine(("telemetry", 0))
        eng.restore_window({"heat_id": "H1", "athlete_id": "a01", "window_start": T, "window_end": T + 30_000,
                            "count": 1, "mask": "1"})
        self.assertEqual(tel(eng, 0, 5, "a01", T), [])       # replay de uma leitura já contada
        self.assertEqual(eng.stats["dup"], 1)
        tel(eng, 0, 7, "a01", T + 30_000)                    # abre [T+30 s, T+60 s) no offset 7
        self.assertEqual(eng.commit_offsets({0: 8}), {0: 7}) # não se commita para lá do que ainda é preciso


if __name__ == "__main__":
    unittest.main()
