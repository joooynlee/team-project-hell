import unittest
from config import MAX_TURNS, TOTAL_HOURS
from game import new_game, advance_turn, remaining_hours, d_day, is_finished, progress, cooperation


class GameTests(unittest.TestCase):
    def test_initial(self):
        state = new_game()
        self.assertEqual(remaining_hours(state), 120)
        self.assertEqual(d_day(state), 'D-5')
        self.assertEqual(progress(state), 0)
        self.assertEqual(cooperation(state), 48)
        self.assertEqual(sum(task['weight'] for task in state['tasks'].values()), 100)

    def test_deadline(self):
        state = new_game()
        for _ in range(4):
            advance_turn(state)
        self.assertEqual(d_day(state), 'D-4')
        for _ in range(MAX_TURNS - 4):
            advance_turn(state)
        self.assertTrue(is_finished(state))
        self.assertEqual(state['elapsed_hours'], TOTAL_HOURS)
        self.assertEqual(state['turn'], 20)
        advance_turn(state)
        self.assertEqual(state['turn'], 20)

    def test_completion(self):
        state = new_game()
        for task in state['tasks'].values():
            task['status'] = 'done'
        self.assertTrue(is_finished(state))
        advance_turn(state)
        self.assertEqual(state['turn'], 0)


if __name__ == '__main__':
    unittest.main()
