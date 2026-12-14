"""Testes nossos da recuperação depois de um crash (DDR D4 e D6), com o atraso lido como o cliente real o lê.

Depois de um restart, o kafka-python esvazia uma partição de cada vez. O harness público afasta as partições no máximo
60 s; aqui uma partição é lida até ao fim antes de a seguinte começar, como se viu na plataforma (ensaio da E1).
Correr a partir da pasta scoring_engine:   py -m unittest discover -s tests -k CatchUp -v
"""
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, os.environ.get("ENGINE_DIR", str(HERE.parent)))

import harness as H                        # noqa: E402
from engine import MAX_DRIFT_MS, Engine    # noqa: E402

T = 1_800_000_000_000
OUT = {"leaderboard": "lb", "windows": "win", "late": "late"}
CLOCK = [("telemetry", p) for p in range(4)] + [("buoy", 0)]
IDLE_MS = 8_000                            # 2 s reais a speedup 4


class Platform:
    """Um log por partição, os tópicos de saída e os offsets confirmados; o motor pode morrer e voltar."""

    def __init__(self, scenario):
        self.logs = H.build_logs(scenario)
        self.sinks = {t: H.Sink() for t in H.OUT.values()}
        self.committed = {src: 0 for src in CLOCK}
        self.now = 0
        self.start()

    def start(self):
        """Arranque do main.py: janelas fechadas, depois os offsets confirmados; notas e controlo desde o início."""
        self.engine = Engine(H.OUT)
        for v in self.sinks[H.OUT["windows"]].data.values():
            self.engine.restore_window(v)
        for src in CLOCK:
            self.engine.add_source(*src)
        self.pos = {src: self.committed.get(src, 0) for src in self.logs}

    def read(self, src, n):
        """Lê n mensagens de uma partição, publica e só depois confirma os offsets (flush, commit)."""
        out = []
        for i in range(self.pos[src], self.pos[src] + n):
            key, value, _ = self.logs[src][i]
            out += self.engine.handle(src[0], src[1], i, key, value)
        self.pos[src] += n
        self.flush(out)

    def flush(self, out):
        for topic, key, value in out:
            self.sinks[topic].put(key, value)
        for p, off in self.engine.commit_offsets({p: self.pos[("telemetry", p)] for p in range(4)}).items():
            self.committed[("telemetry", p)] = off
        self.committed[("buoy", 0)] = self.pos[("buoy", 0)]

    def next_ms(self, src):
        log = self.logs[src]
        return log[self.pos[src]][2] if self.pos[src] < len(log) else float("inf")

    def live(self, until):
        """O motor acompanha a bateria: as mensagens são lidas pela ordem de entrega."""
        while True:
            src = min(self.logs, key=self.next_ms)
            if self.next_ms(src) > until:
                break
            self.now = self.next_ms(src)
            for s in CLOCK:
                idle = self.next_ms(s) > self.now + IDLE_MS
                if idle != (s in self.engine.idle):
                    self.flush(self.engine.set_idle(*s, idle))
            self.read(src, 1)
        self.now = until

    def backlog(self, until, order, partitions=None):
        """O atraso até `until`, uma partição inteira de cada vez. Com `partitions`, só se leem as primeiras."""
        for src in order[:partitions]:
            self.read(src, sum(1 for m in self.logs[src][self.pos[src]:] if m[2] <= until))
        self.now = until


class CatchUpTests(unittest.TestCase):
    ORDERS = [[0, 1, 2, 3], [3, 2, 1, 0], [2, 0, 3, 1]]

    def order(self, telemetry):
        return [("ride", 1), ("control", 0), *(("telemetry", p) for p in telemetry), ("buoy", 0), ("ride", 0)]

    def check(self, sc, pl):
        for s in CLOCK:                                        # a bateria acabou e todas as partições se calaram
            pl.flush(pl.engine.set_idle(*s, True))
        windows, late = sc.expected_windows()
        counted = {(v["athlete_id"], v["window_start"] - H.T0): v["count"]
                   for v in pl.sinks[H.OUT["windows"]].data.values() if v["count"]}
        self.assertEqual({(v["athlete_id"], v["ts"] - H.T0) for v in pl.sinks[H.OUT["late"]].data.values()}, late)
        self.assertEqual(counted, windows)
        board = sorted(pl.sinks[H.OUT["leaderboard"]].data.values(), key=lambda r: r["rank"])
        self.assertEqual([(r["athlete_id"], r["total_x10"]) for r in board],
                         [(r["athlete_id"], r["total_x10"]) for r in sc.expected_final()])

    def test_backlog_read_one_partition_after_the_other(self):
        for seed, telemetry in zip((5, 12, 2026), self.ORDERS):
            sc = H.sc_mod.build_scenario(seed, 10)
            with self.subTest(seed=seed):
                pl = Platform(sc)
                pl.live(305_000)
                pl.start()                                     # morto 58 s reais, como no ensaio: 232 s de evento
                pl.backlog(537_000, self.order(telemetry))
                pl.live(10 ** 9)
                self.check(sc, pl)

    def test_engine_returns_after_the_heat_and_the_buoy_goes_idle_first(self):
        sc = H.sc_mod.build_scenario(5, 10)
        pl = Platform(sc)
        pl.live(480_000)
        pl.start()
        pl.backlog(10 ** 9, [("buoy", 0), *self.order([0, 1, 2, 3])[:-2], ("ride", 0)])   # tudo já foi enviado
        for s in [("buoy", 0), *CLOCK[:4]]:
            pl.flush(pl.engine.set_idle(*s, True))
        rows = pl.sinks[H.OUT["windows"]].data.values()
        self.assertEqual((len(rows), len(pl.engine.win.open)), (8 * 20, 0))    # a última janela também fecha
        late = len(pl.sinks[H.OUT["late"]].data)
        self.assertEqual(sum(v["count"] for v in rows) + late, sc.counts()["telemetry_total"])

    def test_second_crash_in_the_middle_of_the_catch_up(self):
        sc = H.sc_mod.build_scenario(5, 10)
        for telemetry in self.ORDERS:
            with self.subTest(order=telemetry):
                pl = Platform(sc)
                pl.live(305_000)
                pl.start()
                pl.backlog(450_000, self.order(telemetry), partitions=4)     # duas partições de telemetria lidas
                self.assertTrue(any(pl.engine.waiting.values()))             # ... e à espera das outras
                pl.start()                                                   # segundo crash: a fila perde-se
                pl.backlog(537_000, self.order(telemetry[::-1]))
                pl.live(10 ** 9)
                self.check(sc, pl)


class WaitingTests(unittest.TestCase):
    """CatchUp, regra a regra: quem se adianta espera."""

    def setUp(self):
        self.eng = Engine(OUT)
        for p in (0, 1):
            self.eng.add_source("telemetry", p)

    def tel(self, p, off, a, ts):
        return self.eng.handle("telemetry", p, off, a, {"athlete_id": a, "heat_id": "H1", "ts": ts, "phase": "ride",
                                                        "speed_kmh": 40.0, "hr_bpm": 120.0, "accel_g": 1.0})

    def test_catch_up_late_reading_is_still_late(self):
        self.tel(0, 0, "a01", T + 10_000)
        self.tel(0, 1, "a01", T + 80_000)
        self.tel(0, 2, "a01", T + 11_000)                      # lida antes do P1, mas entregue aos ~80 s: é late
        self.assertEqual(self.eng.stats["ok"] + self.eng.stats["late"], 0)   # o P1 ainda não foi lido: esperam
        self.tel(1, 0, "a02", T + 10_000)
        self.tel(1, 1, "a02", T + 80_000)
        self.assertEqual(self.eng.stats, {"ok": 4, "late": 1, "dup": 0, "ride_applied": 0, "ride_ignored": 0})

    def test_catch_up_small_drift_does_not_wait(self):
        self.tel(1, 0, "a02", T)
        self.tel(0, 0, "a01", T + MAX_DRIFT_MS)                # no limite: tratada logo
        self.assertEqual(self.eng.stats["ok"], 2)
        self.tel(0, 1, "a01", T + MAX_DRIFT_MS + 500)          # para lá do limite: espera
        self.assertEqual(self.eng.stats["ok"], 2)

    def test_catch_up_commit_stops_at_the_first_waiting_record(self):
        self.tel(1, 0, "a02", T)
        self.tel(0, 40, "a01", T + 60_000)                     # espera: só existe em memória
        self.tel(0, 41, "a01", T + 60_500)
        self.assertEqual(self.eng.commit_offsets({0: 42, 1: 1}), {0: 40, 1: 0})

    def test_catch_up_idle_partitions_release_the_queue(self):
        self.tel(1, 0, "a02", T)
        self.tel(0, 0, "a01", T + 60_000)
        self.eng.set_idle("telemetry", 0, True)                # em dia com o log, mas ainda com uma leitura à espera
        self.assertEqual((self.eng.stats["ok"], self.eng.win.watermark), (1, T))
        self.eng.set_idle("telemetry", 1, True)                # ninguém mais vai entregar nada: a fila é tratada
        self.assertEqual((self.eng.stats["ok"], self.eng.win.watermark), (2, T + 60_000))


if __name__ == "__main__":
    unittest.main()
