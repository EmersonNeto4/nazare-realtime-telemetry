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
        raise NotImplementedError

    # ---- event-time clock ---------------------------------------------------------------------
    def add_source(self, kind: str, partition: int) -> None:
        """Register an input partition that contributes to the watermark (called by main.py / the harness for
        every telemetry and buoy partition before the first record is handled)."""
        raise NotImplementedError

    def set_idle(self, kind: str, partition: int, idle: bool) -> list[tuple]:
        """Mark a partition idle (caught up with the log and silent) or active again. An idle partition does not
        hold the watermark back. Returns the windows that closed because the clock moved (same tuples as handle)."""
        raise NotImplementedError

    def restore_window(self, value: dict) -> None:
        """Called at start-up once per record found on the windows topic."""
        raise NotImplementedError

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
        raise NotImplementedError

    def drain(self) -> list[tuple]:
        """Close everything. Only used by offline runs that reach the end of the input."""
        raise NotImplementedError

    def commit_offsets(self, next_offsets: dict) -> dict:
        raise NotImplementedError
