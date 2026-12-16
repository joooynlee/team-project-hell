import json
import unittest

from game import new_game, complete_leader_task, progress
from live_turn import process_live_turn


def decisions(mode="work", reply=True):
    return [{"speaker": key, "mode": mode, "reply": reply,
             "cooperation": 0, "atmosphere": 0}
            for key in ("freshman", "returning", "job_seeker")]


def fake(commands=None, choices=None, replies=None, snapshots=None):
    def request(messages):
        data = json.loads(messages[1]["content"])
        if "confirmed_events" in data:
            if snapshots is not None:
                snapshots.append(data)
            return json.dumps({"responses": replies or []})
        return json.dumps({"commands": commands or [],
                           "decisions": choices if choices is not None else decisions()})
    return request


class LiveTurnTests(unittest.TestCase):
    def test_chat_assign_before_work_and_render(self):
        state = new_game()
        complete_leader_task(state, "planning")
        msg = "새내기님이 자료조사 맡아주세요. 복학생님이 PPT 맡아주세요."
        commands = [
            {"type": "assign", "task": "research", "owner": "freshman",
             "evidence": "새내기님이 자료조사 맡아주세요"},
            {"type": "assign", "task": "ppt", "owner": "returning",
             "evidence": "복학생님이 PPT 맡아주세요"},
        ]
        snapshots = []
        process_live_turn(state, msg, fake(commands, snapshots=snapshots))
        self.assertEqual(state["tasks"]["research"]["owner"], "freshman")
        self.assertEqual(state["tasks"]["research"]["status"], "in_progress")
        self.assertEqual(state["tasks"]["ppt"]["owner"], "returning")
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        self.assertEqual(snapshots[0]["tasks"]["research"]["status"], "in_progress")
        self.assertEqual(state["elapsed_hours"], 6)

    def test_approval_and_notes(self):
        state = new_game()
        state["tasks"]["planning"]["requirements"] = {"scope": {"text": "주제별 실태 조사", "turn": 0}}
        msg = "전체 기획 완료할게요. PPT는 화이트톤으로."
        process_live_turn(state, msg, fake([
            {"type": "approve", "task": "planning", "evidence": "전체 기획 완료할게요"},
            {"type": "note", "task": "ppt", "evidence": "PPT는 화이트톤으로"},
        ]))
        self.assertEqual(progress(state), 15)
        self.assertEqual(state["tasks"]["ppt"]["notes"], ["PPT는 화이트톤으로"])
        self.assertEqual(state["tasks"]["research"]["status"], "in_progress")

    def test_actual_work_ticks_and_no_chain(self):
        state = new_game()
        complete_leader_task(state, "planning")
        process_live_turn(state, "시작", fake())
        process_live_turn(state, "지연", fake(choices=decisions("defer")))
        self.assertEqual(state["tasks"]["research"]["work_ticks"], 0)
        process_live_turn(state, "계속", fake())
        self.assertEqual(state["tasks"]["research"]["status"], "in_progress")
        process_live_turn(state, "계속", fake())
        process_live_turn(state, "계속", fake())
        # The stronger low-cooperation penalty requires a fourth work tick.
        self.assertEqual(state["tasks"]["research"]["work_ticks"], 3)
        self.assertEqual(progress(state), 15)
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        process_live_turn(state, "계속", fake())
        self.assertEqual(state["tasks"]["research"]["work_ticks"], 4)
        self.assertEqual(progress(state), 40)
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        process_live_turn(state, "계속", fake())
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        state["tasks"]["research"]["deliverable"]["shared"] = True
        process_live_turn(state, "계속", fake())
        self.assertEqual(state["tasks"]["ppt"]["status"], "in_progress")

    def test_no_forged_assignment_or_ai_approval(self):
        state = new_game()
        complete_leader_task(state, "planning")
        process_live_turn(state, "자료조사 완료할게요", fake([
            {"type": "assign", "task": "research", "owner": "freshman", "evidence": "새내기님이 자료조사"},
            {"type": "approve", "task": "research", "evidence": "자료조사 완료할게요"},
        ]))
        self.assertEqual(state["tasks"]["research"]["owner"], "job_seeker")
        self.assertEqual(progress(state), 15)

    def test_reply_filter_and_ghost_limit(self):
        state = new_game()
        choices = decisions("defer", False)
        for _ in range(3):
            process_live_turn(state, "확인", fake(choices=choices))
        self.assertEqual(state["agents"]["job_seeker"]["ghost_streak"], 0)
        process_live_turn(state, "확인", fake(choices=choices, replies=[
            {"speaker": "job_seeker", "text": "엑셀 업로드했습니다"},
        ]))
        self.assertEqual(state["agents"]["job_seeker"]["ghost_streak"], 0)
        self.assertFalse(any("업로드" in m["content"] for m in state["messages"]))

    def test_render_failure_rolls_back(self):
        state = new_game()
        original = json.dumps(state, ensure_ascii=False)
        def request(messages):
            if "confirmed_events" in json.loads(messages[1]["content"]):
                raise RuntimeError("API error")
            return json.dumps({"commands": [], "decisions": decisions()})
        with self.assertRaises(RuntimeError):
            process_live_turn(state, "시작", request)
        self.assertEqual(json.dumps(state, ensure_ascii=False), original)


if __name__ == "__main__":
    unittest.main()
