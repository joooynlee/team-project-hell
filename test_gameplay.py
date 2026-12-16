"""Workflow regressions for PDF 7-1; no live API."""
import unittest
import json
from game import new_game, complete_leader_task
from live_turn import process_live_turn
from gameplay import blocked, control
from conversation import ensure_deliverables
from artifacts import create_draft


def run(state, msg, commands=(), intents=(), responses=()):
    def request(messages):
        payload = json.loads(messages[1]["content"])
        if "confirmed_events" in payload:
            return json.dumps({"responses": list(responses)})
        return json.dumps({"commands": list(commands), "intents": list(intents),
                           "decisions": [dict(speaker=k, mode="work", reply=False)
                                         for k in state["agents"]]})
    process_live_turn(state, msg, request)


class GameplayTests(unittest.TestCase):
    def test_greeting_no_planning_and_explicit_scope(self):
        state = new_game()
        run(state, "안녕하세요")
        self.assertEqual(state["tasks"]["planning"]["status"], "pending")
        msg = "전체 기획은 학습 영향을 조사합니다. 전체 기획 완료합니다"
        run(state, msg, [{"type":"approve","task":"planning","evidence":"전체 기획 완료합니다"}],
            [{"type":"task_instruction","target":"all","task":"planning","slot":"scope",
              "evidence":"전체 기획은 학습 영향을 조사합니다"}])
        self.assertEqual(state["tasks"]["planning"]["status"], "done")

    def test_share_then_review_gate(self):
        state = new_game()
        complete_leader_task(state, "planning")
        task = state["tasks"]["research"]
        task.update(status="done", quality=60, completed_by="job_seeker")
        ensure_deliverables(state)
        self.assertEqual(blocked(state, "ppt"), ["research"])
        control(state, "research", "review_gate", "자료조사 검토 후 PPT")
        msg = "자료조사 공유해주세요"
        run(state, msg, intents=[{"type":"request_deliverable","target":"owner","task":"research","evidence":msg}])
        self.assertTrue(state["tasks"]["research"]["deliverable"]["shared"])
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        self.assertEqual(blocked(state, "ppt"), ["research"])
        control(state, "research", "accept", "자료조사 검토 승인")
        run(state, "계속")
        self.assertEqual(state["tasks"]["ppt"]["status"], "in_progress")

    def test_revision_invalidates_downstream(self):
        state = new_game()
        for key in ("research", "ppt", "script"):
            state["tasks"][key].update(status="done", quality=60)
        ensure_deliverables(state)
        state["tasks"]["ppt"]["deliverable"]["shared"] = True
        self.assertTrue(control(state, "ppt", "revise", "PPT 결론 보완해주세요"))
        self.assertEqual(state["tasks"]["ppt"]["status"], "pending")
        self.assertEqual(state["tasks"]["script"]["status"], "pending")
        self.assertNotIn("deliverable", state["tasks"]["script"])
        self.assertTrue(state["tasks"]["ppt"]["review_required"])

    def test_hold_cannot_be_overridden_by_work(self):
        state = new_game()
        complete_leader_task(state, "planning")
        msg = "자료조사 잠시 보류"
        run(state, msg, [{"type":"hold","task":"research","evidence":msg}])
        for _ in range(5):
            run(state, "계속")
        self.assertEqual(state["tasks"]["research"]["status"], "pending")
        msg = "자료조사 재개"
        run(state, msg, [{"type":"resume","task":"research","evidence":msg}])
        self.assertEqual(state["tasks"]["research"]["status"], "in_progress")

    def test_ppt_count_and_topic(self):
        state = new_game()
        state["topic"] = "대학생의 숏폼 콘텐츠 이용 실태"
        task = state["tasks"]["ppt"]
        task["requirements"] = {"slide_count": {"text": "8~10장"}}
        draft = create_draft(state, "ppt", task)
        self.assertEqual(len(draft["points"]), 9)
        self.assertIn("시청 목적", " ".join(draft["points"]))

    def test_natural_factual_reply_and_card(self):
        state = new_game()
        complete_leader_task(state, "planning")
        state["tasks"]["research"].update(status="done", quality=60)
        msg = "자료조사 공유해주세요"
        run(state, msg, intents=[{"type":"request_deliverable","target":"owner","task":"research","evidence":msg}],
            responses=[{"speaker":"job_seeker","text":"정리했습니다. 여기 봐주세요.","facts":[0]}])
        reply = state["messages"][-1]
        self.assertEqual(reply["content"], "정리했습니다. 여기 봐주세요.")
        self.assertTrue(reply["artifacts"])
        self.assertEqual(state["agents"]["freshman"]["ghost_streak"], 0)


if __name__ == "__main__":
    unittest.main()
