import unittest
from game import new_game
from gameplay import extra_ticks, finish_quality


class VillainBalanceTests(unittest.TestCase):
    def test_direction_reduces_delay(self):
        state = new_game()
        self.assertEqual(extra_ticks(state, "research", False), 2)
        self.assertEqual(extra_ticks(state, "research", True), 0)
        self.assertEqual(extra_ticks(state, "script", False), 1)
        self.assertEqual(extra_ticks(state, "script", True), 0)

    def test_freshman_direction_improves_quality(self):
        state = new_game()
        task = state["tasks"]["ppt"]
        finish_quality(state, "ppt")
        undirected = task["quality"]
        task["directed"] = True
        finish_quality(state, "ppt")
        self.assertEqual(task["quality"], undirected + 8)

    def test_revision_bonus_is_bounded(self):
        state = new_game()
        task = state["tasks"]["ppt"]
        task.update(revision_history=["revise"], previous_quality=85)
        finish_quality(state, "ppt")
        self.assertEqual(task["quality"], 85)


if __name__ == "__main__":
    unittest.main()
