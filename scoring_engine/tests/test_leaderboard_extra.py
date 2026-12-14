"""Testes nossos da Leaderboard (issue #1, DDR D5): casos que os testes públicos não cobrem.

Correr a partir da pasta scoring_engine:   py -m unittest discover -s tests -k Leaderboard -v
"""
import itertools
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("ENGINE_DIR", str(HERE.parent)))

from core import Leaderboard   # noqa: E402


def standings_after(msgs, athletes=()):
    lb = Leaderboard(athletes=athletes)
    for ride_id, athlete_id, rev, score, valid in msgs:
        lb.apply_score(ride_id, athlete_id, rev, score, 0, valid)
    return lb.standings()


class LeaderboardExtraTests(unittest.TestCase):
    def test_same_rev_conflict_is_order_insensitive(self):
        # Two different messages with the same (ride, rev) should not exist, but if they do the result must
        # still not depend on which one arrives first.
        a = ("r1", "a01", 2, 70, True)
        b = ("r1", "a01", 2, 85, True)
        self.assertEqual(standings_after([a, b]), standings_after([b, a]))

    def test_unregistered_athlete_appears(self):
        rows = standings_after([("r1", "a09", 1, 50, True)], athletes=["a01"])
        self.assertEqual([r["athlete_id"] for r in rows], ["a09", "a01"])
        self.assertEqual(rows[0]["total_x10"], 50)

    def test_void_ride_not_counted(self):
        rows = standings_after([("r1", "a01", 1, 90, False), ("r2", "a01", 1, 40, True)])
        self.assertEqual((rows[0]["total_x10"], rows[0]["best_x10"], rows[0]["rides_counted"]), (40, 40, 1))

    def test_every_permutation_with_duplicates_gives_same_result(self):
        # Revisions, a void, a revision that overtakes the one it replaces, and duplicates (the replay of a crash).
        msgs = [("r1", "a01", 1, 70, True), ("r1", "a01", 2, 55, True),
                ("r2", "a01", 1, 80, True), ("r2", "a01", 2, 0, False),
                ("r3", "a02", 1, 60, True), ("r3", "a02", 1, 60, True),
                ("r1", "a01", 2, 55, True)]
        results = {tuple(map(lambda r: tuple(sorted(r.items())), standings_after(p)))
                   for p in itertools.permutations(msgs)}
        self.assertEqual(len(results), 1)
        final = standings_after(msgs)
        self.assertEqual([(r["athlete_id"], r["total_x10"]) for r in final], [("a02", 60), ("a01", 55)])


if __name__ == "__main__":
    unittest.main()
