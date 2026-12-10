import json
import unittest

from agents import generate_responses, parse_responses
from game import new_game, complete_leader_task, process_turn
from prompts import build_messages


class AgentTests(unittest.TestCase):
    def test_prompt_context(self):
        state = new_game()
        messages = build_messages(state, "업무 부탁해")
        snapshot = json.loads(messages[1]["content"])
        self.assertEqual(snapshot["player_message"], "업무 부탁해")
        self.assertEqual(snapshot["tasks"]["ppt"]["blocked_by"], ["research"])
        self.assertNotIn("start_task", snapshot["tasks"]["research"]["allowed_actions"])
        complete_leader_task(state, "planning")
        snapshot = json.loads(build_messages(state, "시작")[1]["content"])
        self.assertIn("start_task", snapshot["tasks"]["research"]["allowed_actions"])
        self.assertIn("취준생 후니쓰", messages[0]["content"])

    def test_injected_request(self):
        state = new_game()
        complete_leader_task(state, "planning")
        def request(messages):
            return json.dumps({"responses": [{
                "speaker": "job_seeker", "text": "시작할게요.",
                "actions": [{"type": "start_task", "task": "research"},
                            {"type": "cooperation", "delta": 5}],
            }]})
        process_turn(state, "범위는 세 가지로 부탁해", lambda s, m: generate_responses(s, m, request))
        self.assertEqual(state["tasks"]["research"]["status"], "in_progress")
        self.assertEqual(state["agents"]["job_seeker"]["cooperation"], 20)
        self.assertEqual(state["turn"], 1)

    def test_bad_json(self):
        for raw in ("not json", "[]", "{}", '{"responses":null}', '{"responses":[1,2,3,4]}'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    parse_responses(raw)
        self.assertEqual(parse_responses('{"responses":[]}'), [])


if __name__ == "__main__":
    unittest.main()
