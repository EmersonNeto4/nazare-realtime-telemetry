"""Scoring engine - stream-processing building blocks (YOU implement this file).

Two classes, no Kafka and no I/O. Everything here must be testable with `python -m unittest`.
Read section 5 of the assignment (the Design Decision Register) before you write any code.
"""
from __future__ import annotations

SLOT_MS = 500          # telemetry period; one bit of the window mask per slot
SPEED_SCALE = 100      # speed_kmh has 2 decimals  -> integer arithmetic only, see Q3.2
HR_SCALE = 10          # hr_bpm has 1 decimal
ACC_SCALE = 100        # accel_g has 2 decimals


class Leaderboard:
    """Standing of each athlete = sum of the `best_n` highest VALID final ride scores.

    A ride is identified by `ride_id`; each message about it carries a revision number `rev`.
    Required properties (they are tested):
      * the highest revision wins, whatever the arrival order;
      * applying the same message twice changes nothing;
      * applying a set of messages in any order gives the same standings.
    Scores are integers in tenths of a point (score_x10 = 84 means 8.4).
    """

    def __init__(self, best_n: int = 2, athletes=()):
        self.best_n = best_n
        self.rides = {}  # ride_id -> (athlete_id, rev, score_x10, valid): the "largest" version seen so far
        self.athletes = set()  # athlete_id
        self.register(athletes)  # make them appear in the standings even before their first scored ride

    def register(self, athletes) -> None:
        """Make athletes appear in the standings even before their first scored ride."""
        self.athletes.update(athletes)

    @staticmethod
    def _version(rev, score_x10, valid) -> tuple:
        """Total order on the versions of one ride. The merge keeps the maximum (DDR D5).

        `rev` decides; `score_x10` and `valid` only break ties between two different messages with the same `rev`
        (which should not happen), so that even then the result does not depend on the arrival order.
        max() is commutative, associative and idempotent: order, batching and duplicates do not matter.
        The event time is deliberately not used: neither arrival order nor timestamps can be trusted.
        """
        return (int(rev), int(score_x10), bool(valid))

    def apply_score(self, ride_id: str, athlete_id: str, rev: int, score_x10: int, event_ts_ms: int,
                    valid: bool = True) -> bool:
        """Merge one message. Return True only if the state changed. A void ride (valid=False) counts as 0 and
        is excluded from `rides_counted`."""
        self.athletes.add(athlete_id)
        new = self._version(rev, score_x10, valid)
        cur = self.rides.get(ride_id)
        if cur is not None and self._version(*cur[1:]) >= new:
            return False                       # stale revision or duplicate: nothing changes
        self.rides[ride_id] = (athlete_id, *new)
        return True

    def standings(self) -> list[dict]:
        """Rows sorted by (-total_x10, -best_x10, athlete_id). Each row:
        {"athlete_id", "total_x10", "best_x10", "rides_counted", "rank"}  (rank starts at 1, unique)."""
        valid_scores = {a: [] for a in self.athletes}
        for athlete_id, _rev, score_x10, valid in self.rides.values():
            if valid:                          # a void ride counts as 0 and is not counted
                valid_scores[athlete_id].append(score_x10)
        rows = []
        for athlete_id, scores in valid_scores.items():
            top = sorted(scores, reverse=True)[:self.best_n]
            rows.append({"athlete_id": athlete_id, "total_x10": sum(top), "best_x10": top[0] if top else 0,
                         "rides_counted": len(top)})
        rows.sort(key=lambda r: (-r["total_x10"], -r["best_x10"], r["athlete_id"]))
        for rank, row in enumerate(rows, 1):
            row["rank"] = rank
        return rows

    @staticmethod
    def diff(current: list[dict], previous: list[dict]) -> list[dict]:
        """Rows of `current` that are new or different from `previous` (matched by athlete_id)."""
        before = {r["athlete_id"]: r for r in previous}
        return [r for r in current if before.get(r["athlete_id"]) != r]


class WindowAggregator:
    """Tumbling event-time windows per athlete, driven by a watermark.

    Definitions (all times are epoch milliseconds):
      window_start = ts - ts % size_ms
      watermark    = the largest event time seen so far on ANY input (global, not per athlete)
      a window is closed when watermark >= window_end + allowed_lateness_ms
      add() returns 'late' if the record's window is closed or would be closed at the current watermark,
                    'dup'  if the record's 500 ms slot is already counted for that window,
                    'ok'   otherwise
    Closed windows are remembered together with the bitmask of the slots they contained (`closed`), so that a
    record replayed after a restart can be told apart: slot set -> 'dup', slot not set -> 'late'.
    """

    def __init__(self, size_ms: int = 30_000, allowed_lateness_ms: int = 20_000, expected=(), empty_until=None):
        self.size_ms = size_ms
        self.allowed_lateness_ms = allowed_lateness_ms
        self.expected = set(expected)  # athlete_id
        self.empty_until = empty_until  # epoch ms (heat end); if None, no empty rows are produced
        self.empty_from = None          # epoch ms (heat start), set by the engine; None -> earliest window seen
        self.watermark = None           # epoch ms; if None, no records have been seen yet
        # The watermark is moved ONLY by advance_watermark(): the engine owns the clock (minimum over partitions,
        # DDR D4). If add() moved it to the largest ts seen, a partition running ahead would close windows early.
        self.open = {}                  # (athlete_id, window_start) -> running state of an open window
        self.closed = {}                # (athlete_id, window_start) -> mask (int) of the slots it contained
        self._first_ws = None           # earliest window start seen (fallback for empty_from)
        self._empty_next = None         # next window of the heat grid to check for empty rows

    def _closable(self, ws: int) -> bool:
        return self.watermark is not None and self.watermark >= ws + self.size_ms + self.allowed_lateness_ms

    def _seen(self, ws: int) -> None:
        if self._first_ws is None or ws < self._first_ws:
            self._first_ws = ws

    def add(self, athlete_id, ts_ms, speed_kmh, hr_bpm, accel_g, src=None) -> str:
        """src = (partition, offset) of the Kafka record; used by low_water(). Return 'ok' | 'late' | 'dup'."""
        ws = ts_ms - ts_ms % self.size_ms      # Python's % is never negative: correct also for ts < 0
        slot = (ts_ms - ws) // SLOT_MS
        bit = 1 << slot
        key = (athlete_id, ws)
        # 'dup' is decided before 'late': a copy of a reading that was already counted must never also go to the
        # late side output, or it would be counted twice (conservation, check K4).
        if key in self.closed:
            return "dup" if self.closed[key] & bit else "late"
        w = self.open.get(key)
        if w is not None and w["mask"] & bit:
            return "dup"
        if self._closable(ws):
            return "late"
        if w is None:
            w = self.open[key] = self._new_state()
            self._seen(ws)
        # Integer arithmetic (DDR D12): integer sums are exact, so the result does not depend on arrival order.
        sp, hr, acc = round(speed_kmh * SPEED_SCALE), round(hr_bpm * HR_SCALE), round(accel_g * ACC_SCALE)
        w["count"] += 1
        w["mask"] |= bit
        w["speed_sum"] += sp
        w["hr_sum"] += hr
        w["speed_max"] = sp if w["speed_max"] is None else max(w["speed_max"], sp)
        w["hr_max"] = hr if w["hr_max"] is None else max(w["hr_max"], hr)
        w["acc_max"] = acc if w["acc_max"] is None else max(w["acc_max"], acc)
        if src is not None:                    # lowest offset per partition still needed by this window
            p, off = src
            if p not in w["src"] or off < w["src"][p]:
                w["src"][p] = off
        return "ok"

    @staticmethod
    def _new_state() -> dict:
        return {"count": 0, "mask": 0, "speed_sum": 0, "hr_sum": 0,
                "speed_max": None, "hr_max": None, "acc_max": None, "src": {}}

    def advance_watermark(self, ts_ms: int) -> None:
        if self.watermark is None or ts_ms > self.watermark:   # never moves backwards
            self.watermark = ts_ms

    def _row(self, athlete_id: str, ws: int, w: dict) -> dict:
        n = w["count"]

        def mean(total, scale):
            return total / (n * scale) if n else None      # one division at the end; None = no data

        def peak(value, scale):
            return value / scale if value is not None else None

        return {"athlete_id": athlete_id, "window_start": ws, "window_end": ws + self.size_ms, "count": n,
                "speed_mean": mean(w["speed_sum"], SPEED_SCALE), "speed_max": peak(w["speed_max"], SPEED_SCALE),
                "hr_mean": mean(w["hr_sum"], HR_SCALE), "hr_max": peak(w["hr_max"], HR_SCALE),
                "accel_max": peak(w["acc_max"], ACC_SCALE), "mask": format(w["mask"], "x")}

    def _empty_rows(self, flush: bool) -> list[dict]:
        """Rows with count 0 for expected athletes without data in a window of the heat grid that can be closed.
        Without them a write-triggered alarm could never see a silent athlete (DDR D11)."""
        if not self.expected or self.empty_until is None:
            return []
        start = self.empty_from if self.empty_from is not None else self._first_ws
        if start is None:
            return []
        ws = start - start % self.size_ms if self._empty_next is None else self._empty_next
        rows = []
        while ws < self.empty_until and (flush or self._closable(ws)):
            for athlete_id in sorted(self.expected):
                key = (athlete_id, ws)
                if key not in self.open and key not in self.closed:
                    self.closed[key] = 0
                    rows.append(self._row(athlete_id, ws, self._new_state()))
            ws += self.size_ms
        self._empty_next = ws
        return rows

    def pop_closed(self, flush: bool = False) -> list[dict]:
        """Close every window the watermark has passed (all windows if flush=True) and return one dict per
        window with: athlete_id, window_start, window_end, count, speed_mean, speed_max, hr_mean, hr_max,
        accel_max, mask (hex string). Sorted by (window_start, athlete_id).
        For every expected athlete that sent nothing in a window inside the heat, return a row with count 0
        (see Q3.4: why is an empty row needed?)."""
        rows = []
        for key in [k for k in self.open if flush or self._closable(k[1])]:
            w = self.open.pop(key)
            self.closed[key] = w["mask"]       # a closed window is not forgotten: its mask tells dup from late
            rows.append(self._row(key[0], key[1], w))
        rows += self._empty_rows(flush)
        rows.sort(key=lambda r: (r["window_start"], r["athlete_id"]))
        return rows

    def restore_closed(self, athlete_id: str, window_start: int, mask_hex: str) -> None:
        """Re-register a window that was emitted before a restart."""
        key = (athlete_id, int(window_start))
        self.open.pop(key, None)
        self.closed[key] = int(mask_hex, 16)
        self._seen(key[1])

    def low_water(self, next_offsets: dict) -> dict:
        """For each partition in next_offsets, the offset that may be committed without losing records that
        still belong to an open window."""
        return {p: min([nxt] + [w["src"][p] for w in self.open.values() if p in w["src"]])
                for p, nxt in next_offsets.items()}
