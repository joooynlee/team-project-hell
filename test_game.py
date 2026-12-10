import unittest
from config import MAX_TURNS, TOTAL_HOURS
from game import new_game, advance_turn, remaining_hours, d_day, is_finished, progress, cooperation, apply_actions, LEADER_QUALITY, task_quality, quality, balance, grade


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
    
    def test_safe_delta(self):
        state = new_game()
        apply_actions(state, 'job_seeker', [{'type': 'cooperation'}])               # delta 없음 → 변화 없음
        apply_actions(state, 'job_seeker', [{'type': 'cooperation', 'delta': '5'}])  # 문자열 → 변화 없음
        apply_actions(state, 'job_seeker', [{'type': 'cooperation', 'delta': 100}])  # 100 → +10만 반영
        self.assertEqual(state['agents']['job_seeker']['cooperation'], 25)

    def finish_all(self, state, who=None):
        """모든 업무를 완료 처리한다. who를 주면 그 사람이 전부 한 것으로."""
        for task in state['tasks'].values():
            owner = who or task['owner']
            task['status'] = 'done'
            task['completed_by'] = owner
            task['quality'] = LEADER_QUALITY if owner == 'leader' else task_quality(state['agents'][owner])

    def test_score_own_tasks(self):
        state = new_game()
        self.finish_all(state)  # 각자 자기 업무
        self.assertEqual(quality(state), 62)
        self.assertEqual(balance(state), 100)
        self.assertEqual(grade(state), 73)

    def test_score_one_person(self):
        state = new_game()
        self.finish_all(state, who='freshman')  # 새내기 혼자 전부
        self.assertEqual(quality(state), 53)
        self.assertEqual(balance(state), 0)
        self.assertEqual(grade(state), 37)

    def test_score_nothing_done(self):
        state = new_game()
        self.assertEqual(grade(state), 0)


    def test_process_turn(self):
        from game import process_turn
        from mock_agents import generate_responses
        state = new_game()
        from game import complete_leader_task
        self.assertTrue(complete_leader_task(state, "planning"))
        process_turn(state, "시작하자", generate_responses)
        self.assertEqual(state["turn"], 1)
        self.assertEqual(remaining_hours(state), 114)
        self.assertEqual(state["tasks"]["research"]["status"], "in_progress")
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        self.assertEqual(len(state["messages"]), 4)
        process_turn(state, "진행 상황 알려줘", generate_responses)
        self.assertEqual(progress(state), 15)
        process_turn(state, "자료조사 끝났어?", generate_responses)
        self.assertEqual(state["tasks"]["research"]["status"], "done")
        self.assertEqual(progress(state), 40)
        process_turn(state, "PPT 부탁해", generate_responses)
        self.assertEqual(state["tasks"]["ppt"]["status"], "in_progress")

    def test_turn_ghost_limit(self):
        from game import process_turn
        state = new_game()
        for _ in range(3):
            process_turn(state, "확인 부탁해", lambda s, m: [])
        self.assertEqual(state["agents"]["job_seeker"]["ghost_streak"], 3)
        process_turn(state, "확인 부탁해", lambda s, m: [])
        self.assertEqual(state["agents"]["job_seeker"]["ghost_streak"], 0)
        self.assertEqual(state["messages"][-1]["speaker"], "job_seeker")

    def test_turn_invalid_actions(self):
        from game import process_turn
        state = new_game()
        responses = [{"speaker": "freshman", "text": "네", "actions": [
            None, {"type": "start_task", "task": []},
            {"type": "start_task", "task": "research"},
            {"type": "cooperation", "delta": 100},
            {"type": "cooperation", "delta": 100},
        ]}]
        process_turn(state, "시작", lambda s, m: responses)
        self.assertEqual(state["tasks"]["research"]["status"], "pending")
        self.assertEqual(state["agents"]["freshman"]["cooperation"], 90)

    def test_turn_deadline_and_blank(self):
        from game import process_turn
        state = new_game()
        process_turn(state, " ", lambda s, m: self.fail("blank input"))
        for _ in range(MAX_TURNS):
            process_turn(state, "진행", lambda s, m: [])
        self.assertEqual(state["turn"], MAX_TURNS)
        self.assertTrue(is_finished(state))
        process_turn(state, "마감 이후", lambda s, m: self.fail("finished game"))
        self.assertEqual(state["turn"], MAX_TURNS)

    def test_turn_api_failure(self):
        from game import process_turn
        state = new_game()
        def fail(s, m):
            raise RuntimeError("API unavailable")
        with self.assertRaises(RuntimeError):
            process_turn(state, "시작", fail)
        self.assertEqual(state["turn"], 0)
        self.assertEqual(state["messages"], [])



    def test_mock_full_game(self):
        from game import process_turn, complete_leader_task, contributions
        from mock_agents import generate_responses
        state = new_game()
        self.assertFalse(complete_leader_task(state, "review"))
        self.assertTrue(complete_leader_task(state, "planning"))
        for _ in range(7):
            process_turn(state, "진행 상황 알려줘", generate_responses)
        self.assertEqual(progress(state), 90)
        self.assertTrue(complete_leader_task(state, "review"))
        self.assertTrue(is_finished(state))
        self.assertEqual(remaining_hours(state), 78)
        self.assertEqual(grade(state), 73)
        self.assertEqual(set(contributions(state).values()), {25})

    def test_task_controls(self):
        from game import complete_leader_task, reassign_task, process_turn
        from mock_agents import generate_responses
        state = new_game()
        self.assertFalse(reassign_task(state, "review", "freshman"))
        self.assertTrue(complete_leader_task(state, "planning"))
        for _ in range(4):
            process_turn(state, "진행", generate_responses)
        self.assertFalse(reassign_task(state, "ppt", "freshman"))
        self.assertEqual(state["tasks"]["ppt"]["status"], "in_progress")
        self.assertTrue(reassign_task(state, "ppt", "leader"))
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        self.assertTrue(complete_leader_task(state, "ppt"))
        self.assertFalse(reassign_task(state, "ppt", "returning"))
        while not is_finished(state):
            advance_turn(state)
        self.assertFalse(complete_leader_task(state, "review"))
        self.assertFalse(reassign_task(state, "script", "leader"))


    def test_dependencies(self):
        from game import complete_leader_task, reassign_task, unmet_dependencies
        state = new_game()
        self.assertEqual(unmet_dependencies(state, "ppt"), ["research"])
        apply_actions(state, "freshman", [{"type": "start_task", "task": "ppt"}])
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        self.assertTrue(reassign_task(state, "ppt", "leader"))
        self.assertFalse(complete_leader_task(state, "ppt"))


if __name__ == '__main__':
    unittest.main()
