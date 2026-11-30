"""Scoring engine - the processing logic, independent of Kafka (YOU implement this file).

main.py moves bytes between Kafka and Engine.handle(); tests/harness.py feeds the same class from an
in-memory broker. Do not import Kafka here.
"""
from __future__ import annotations

from core import Leaderboard, WindowAggregator

T_TELEMETRY, T_BUOY, T_RIDE, T_CONTROL = "telemetry", "buoy", "ride", "control"


class Engine:
    def __init__(self, out_topics: dict, best_n: int = 2, window_ms: int = 30_000, lateness_ms: int = 20_000):
        """out_topics has the keys 'leaderboard', 'windows' and 'late' (topic names)."""
        self.out = out_topics
        self.stats = {"ok": 0, "late": 0, "dup": 0, "ride_applied": 0, "ride_ignored": 0}
        self.win = WindowAggregator(window_ms, lateness_ms)
        self.lb = Leaderboard(best_n)
        self.heat_id = None
        self.max_ts = {}           # (kind, partition) -> largest event time seen there; None = nothing read yet
        self.idle = set()          # (kind, partition) of the clock partitions that are idle right now
        self.published = []        # last standings published, so that only the changed rows are sent again

    # ---- event-time clock ---------------------------------------------------------------------
    def add_source(self, kind: str, partition: int) -> None:
        """Register an input partition that contributes to the watermark (called by main.py / the harness for
        every telemetry and buoy partition before the first record is handled)."""
        self.max_ts.setdefault((kind, partition), None)

    def _watermark(self):
        """The minimum, over the active (not idle) sources, of the largest event time seen in each; None if the
        clock cannot move yet."""
        t =[self.max_ts[k] for k in self.max_ts if k not in self.idle]
        if not t:
            return None
        if any(x is None for x in t):
            return None
        return min(t)

    def _advance(self) -> list[tuple]:
        """Give the current watermark to the window stage and return the windows that closed."""
        wm = self._watermark()
        if wm is not None:
            self.win.advance_watermark(wm)        # never moves backwards (checked inside)
        return self._windows_out(self.win.pop_closed())

    def set_idle(self, kind: str, partition: int, idle: bool) -> list[tuple]:
        """Mark a partition idle (caught up with the log and silent) or active again. An idle partition does not
        hold the watermark back. Returns the windows that closed because the clock moved (same tuples as handle)."""

        if idle:
            self.idle.add((kind, partition))
        else:
            self.idle.discard((kind, partition))
        return self._advance()

    def restore_window(self, value: dict) -> None:
        """Called at start-up once per record found on the windows topic."""
        self.win.restore_closed(value["athlete_id"], value["window_start"], value["mask"])

    def handle(self, kind: str, partition: int, offset: int, key, v: dict) -> list[tuple]:
        """Process one input record and return the records to publish as (topic, key, value) tuples.

        kind 'control'   heat_start: register the athletes, remember the heat end, start the clock
        kind 'telemetry' add to the window stage; 'late' readings go to the late topic (key 'athlete|ts')
        kind 'buoy'      only moves the clock (why does it matter? see D4)
        kind 'ride'      merge into the leaderboard; publish only the rows that changed (key = athlete_id)
        After every record, publish the windows that closed (key 'athlete|window_start').

        Clock: the watermark given to the window stage is the MINIMUM, over the active (not idle) partitions
        registered with add_source(), of the largest event time seen in each. It never moves backwards.
        Output values: see section 4.3 of the assignment for the exact fields.
        """

        if self.heat_id is None and "heat_id" in v:
            self.heat_id = v["heat_id"]

        if kind in (T_TELEMETRY, T_BUOY):      # only the clock partitions (add_source) move the watermark
            cur = self.max_ts.get((kind, partition))
            self.max_ts[(kind, partition)] = v["ts"] if cur is None else max(cur, v["ts"])

        if kind == T_CONTROL and v.get("event") == "heat_start":
            self.heat_id = v["heat_id"]
            self.win.expected = set(v["athletes"])
            self.win.empty_from = v["ts"]
            self.win.empty_until = v["heat_end_ts"]
            self.lb.register(v["athletes"])
            out = self._leaderboard_out()
        elif kind == T_TELEMETRY:
            verdict = self.win.add(v["athlete_id"], v["ts"], v["speed_kmh"], v["hr_bpm"], v["accel_g"], src=(partition, offset))
            self.stats[verdict] += 1
            out = []
            if verdict == "late":
                out.append(self._late_out(v))
        elif kind == T_RIDE:
            valid = v["status"] != "void"
            changed = self.lb.apply_score(v["ride_id"], v["athlete_id"], v["rev"], v["score_x10"], v["ts"], valid)
            if changed:
                out = self._leaderboard_out()
            else:
                out = []
            self.stats["ride_applied" if changed else "ride_ignored"] += 1   # changed state, not void/valid
        else:
            out = []

        out += self._advance()
        return out

    def drain(self) -> list[tuple]:
        """Close everything. Only used by offline runs that reach the end of the input."""
        return self._windows_out(self.win.pop_closed(flush=True))

    def commit_offsets(self, next_offsets: dict) -> dict:
        """Offsets that may be committed: never past a record that still belongs to an open window (low-water)."""
        return self.win.low_water(next_offsets)

    # ---- output records (section 4.3); every key and value is deterministic -----------------------------------
    def _windows_out(self, rows: list[dict]) -> list[tuple]:
        return [(self.out["windows"], f"{r['athlete_id']}|{r['window_start']}", {"heat_id": self.heat_id, **r})
                for r in rows]

    def _late_out(self, v: dict) -> tuple:
        return (self.out["late"], f"{v['athlete_id']}|{v['ts']}",
                {"heat_id": self.heat_id, "athlete_id": v["athlete_id"], "ts": v["ts"], "reason": "late"})

    def _leaderboard_out(self) -> list[tuple]:
        """Only the rows that changed since the last publication, never the full table."""
        current = self.lb.standings()
        changed = Leaderboard.diff(current, self.published)
        self.published = current
        return [(self.out["leaderboard"], r["athlete_id"],
                 {"heat_id": self.heat_id, "athlete_id": r["athlete_id"], "rank": r["rank"],
                  "total_x10": r["total_x10"], "best_x10": r["best_x10"], "rides_counted": r["rides_counted"]})
                for r in changed]
