"""Scoring engine - the processing logic, independent of Kafka (YOU implement this file).

main.py moves bytes between Kafka and Engine.handle(); tests/harness.py feeds the same class from an
in-memory broker. Do not import Kafka here.
"""
from __future__ import annotations

from collections import deque

from core import Leaderboard, WindowAggregator

T_TELEMETRY, T_BUOY, T_RIDE, T_CONTROL = "telemetry", "buoy", "ride", "control"
MAX_DRIFT_MS = 5_000       # how far (event time) a telemetry partition may run ahead of the slowest one (DDR D4)


class Engine:
    def __init__(self, out_topics: dict, best_n: int = 2, window_ms: int = 30_000, lateness_ms: int = 20_000):
        """out_topics has the keys 'leaderboard', 'windows' and 'late' (topic names)."""
        self.out = out_topics
        self.stats = {"ok": 0, "late": 0, "dup": 0, "ride_applied": 0, "ride_ignored": 0}
        self.win = WindowAggregator(window_ms, lateness_ms)
        self.lb = Leaderboard(best_n)
        self.heat_id = None
        self.max_ts = {}           # (kind, partition) -> largest event time PROCESSED there; None = nothing yet
        self.read_ts = {}          # (kind, partition) -> largest event time READ there, waiting records included
        self.waiting = {}          # (kind, partition) -> telemetry read but not processed yet: deque of (offset, value)
        self.idle = set()          # (kind, partition) of the clock partitions that are idle right now
        self.published = []        # last standings published, so that only the changed rows are sent again

    # ---- event-time clock ---------------------------------------------------------------------
    def add_source(self, kind: str, partition: int) -> None:
        """Register an input partition that contributes to the watermark (called by main.py / the harness for
        every telemetry and buoy partition before the first record is handled)."""
        self.max_ts.setdefault((kind, partition), None)
        self.read_ts.setdefault((kind, partition), None)

    @staticmethod
    def _later(current, ts):
        return ts if current is None else max(current, ts)

    def _clock(self, src: tuple):
        """Event time reached by one partition, counting the first record that is waiting there (if any)."""
        q = self.waiting.get(src)
        return self._later(self.max_ts[src], q[0][1]["ts"]) if q else self.max_ts[src]

    def _watermark(self):
        """The minimum, over the active (not idle) sources, of the largest event time seen in each; None if the
        clock cannot move yet. When every source is idle nobody has anything left to deliver, so the clock may go to
        the largest event time seen: otherwise, if the buoy went idle before the telemetry, the last windows of a
        heat would never close."""
        # a partition with records still waiting is not finished, even if main.py has already called it idle
        t = [self._clock(k) for k in self.max_ts if k not in self.idle or self.waiting.get(k)]
        if not t:
            return max((x for x in self.max_ts.values() if x is not None), default=None)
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
        return self._release() + self._advance()

    def _release(self, everything: bool = False) -> list[tuple]:
        """Process the waiting telemetry, in clock order, up to MAX_DRIFT_MS ahead of the slowest active partition.

        After a restart the Kafka client hands over the backlog one partition after the other. If each record were
        processed as it is read, the partitions not read yet would hold the watermark back while a late reading of
        the first one arrives, and it would be counted ('ok') instead of 'late'. A partition that runs ahead
        therefore waits for the others, and the verdicts are the ones of an uninterrupted run (DDR D4)."""
        active = [ts for src, ts in self.read_ts.items() if src not in self.idle]
        if not everything and any(ts is None for ts in active):
            return []                              # an active partition has not been read yet: nobody may run ahead
        limit = min(active) + MAX_DRIFT_MS if active and not everything else None
        out = []
        while True:
            heads = [(self._clock(src), src) for src, q in self.waiting.items() if q]
            if not heads:
                return out
            clock, src = min(heads)                # the partition whose clock is furthest behind goes first
            if limit is not None and clock > limit:
                return out
            out += self._telemetry(src, *self.waiting[src][0])
            self.waiting[src].popleft()            # only now: until here its partition counts for the watermark

    def _telemetry(self, src: tuple, offset: int, v: dict) -> list[tuple]:
        """One telemetry record, in its turn: move the clock, ask for the verdict, publish what closed."""
        self.max_ts[src] = self._later(self.max_ts[src], v["ts"])
        verdict = self.win.add(v["athlete_id"], v["ts"], v["speed_kmh"], v["hr_bpm"], v["accel_g"],
                               src=(src[1], offset))
        self.stats[verdict] += 1
        out = [self._late_out(v)] if verdict == "late" else []
        return out + self._advance()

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

        src = (kind, partition)
        if kind in (T_TELEMETRY, T_BUOY):      # only the clock partitions (add_source) move the watermark
            self.add_source(kind, partition)   # no effect if main.py has already registered it
            self.read_ts[src] = self._later(self.read_ts[src], v["ts"])
        if kind == T_TELEMETRY:                # it waits for its turn: _release() processes it now or later
            self.waiting.setdefault(src, deque()).append((offset, v))
            return self._release()
        if kind == T_BUOY:                     # only a clock: it may run ahead, the minimum ignores it
            self.max_ts[src] = self.read_ts[src]
            return self._release() + self._advance()

        if kind == T_CONTROL and v.get("event") == "heat_start":
            self.heat_id = v["heat_id"]
            self.win.expected = set(v["athletes"])
            self.win.empty_from = v["ts"]
            self.win.empty_until = v["heat_end_ts"]
            self.lb.register(v["athletes"])
            out = self._leaderboard_out()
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
        return self._release(everything=True) + self._windows_out(self.win.pop_closed(flush=True))

    def commit_offsets(self, next_offsets: dict) -> dict:
        """Offsets that may be committed: never past a record that still belongs to an open window (low-water), nor
        past one that is still waiting for its turn: both exist only in memory."""
        low = self.win.low_water(next_offsets)
        for (_kind, p), q in self.waiting.items():
            if q and p in low:
                low[p] = min(low[p], q[0][0])
        return low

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
