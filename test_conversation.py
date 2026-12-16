"""Regression cases from Devil's Friend6.pdf (mocked model; no API key)."""
import json
import unittest
from game import new_game, complete_leader_task
from live_turn import process_live_turn
from character_loader import style_guide


def intent(kind, target, evidence, task=None, slot=None):
    return dict(type=kind, target=target, evidence=evidence, task=task, slot=slot)


def turn(state, message, intents, responses=(), captures=None, mode="work"):
    def request(messages):
        payload = json.loads(messages[1]["content"])
        if "confirmed_events" in payload:
            if captures is not None:
                captures.append(payload)
            return json.dumps({"responses": list(responses)}, ensure_ascii=False)
        return json.dumps({"commands": [], "intents": intents, "decisions": [
            dict(speaker=k, mode=mode, reply=False, cooperation=0, atmosphere=0)
            for k in state["agents"]
        ]}, ensure_ascii=False)
    process_live_turn(state, message, request)


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.state = new_game()
        self.state["topic"] = "대학생의 숏폼 콘텐츠 이용 실태"
        complete_leader_task(self.state, "planning")

    def finish_research(self):
        # One start turn + two base work ticks + two low-cooperation ticks.
        for _ in range(4):
            turn(self.state, "계속", [])
        self.assertEqual(self.state["tasks"]["research"]["status"], "in_progress")
        turn(self.state, "계속", [])
        self.assertEqual(self.state["tasks"]["research"]["status"], "done")

    def test_mixed_message_and_independent_work(self):
        msg = "PPT는 8~10장으로 해주세요. 복학생 밥 드셨어요?"
        seen = []
        turn(self.state, msg, [
            intent("task_instruction", "freshman", "PPT는 8~10장으로 해주세요", "ppt", "slide_count"),
            intent("small_talk", "returning", "복학생 밥 드셨어요?")
        ], [{"speaker": "freshman", "text": "넵!! 9장으로 하겠습니다"},
            {"speaker": "returning", "text": "아까 학식 먹었어요ㅋㅋ"}], seen)
        self.assertEqual(set(seen[0]["reply_speakers"]), {"freshman", "returning"})
        self.assertEqual(self.state["tasks"]["research"]["status"], "in_progress")
        self.assertIn("8~10장", self.state["tasks"]["ppt"]["requirements"]["slide_count"]["text"])
        self.assertEqual(self.state["messages"][-1]["content"], "아까 학식 먹었어요ㅋㅋ")

    def test_completed_status_not_generic_even_if_render_missing(self):
        self.finish_research()
        msg = "혹시 자료조사 다 하셨을까요?"
        turn(self.state, msg, [intent("status_question", "owner", msg, "research")])
        self.assertIn("끝냈", self.state["messages"][-1]["content"])
        self.assertEqual(self.state["messages"][-1]["speaker"], "job_seeker")

    def test_share_actual_simulated_summary(self):
        self.finish_research()
        msg = "자료조사 공유 해주시면 감사하겠습니다!"
        turn(self.state, msg, [intent("request_deliverable", "owner", msg, "research")],
             [{"speaker": "job_seeker", "text": "엑셀 업로드했습니다"}])
        result = self.state["tasks"]["research"]["deliverable"]
        self.assertTrue(result["shared"])
        self.assertIn(result["points"][0], self.state["messages"][-1]["artifacts"][0]["points"])
        self.assertIn("실제 조사 수치", self.state["messages"][-1]["artifacts"][0]["limitation"])
        self.assertNotIn("업로드", self.state["messages"][-1]["content"])

    def test_correction_replaces_slot_and_relative_date(self):
        first = "내일 오전까지 자료조사 해주세요"
        turn(self.state, first, [intent("task_instruction", "owner", first, "research", "deadline")])
        self.assertEqual(self.state["tasks"]["research"]["requirements"]["deadline"]["date"], "2026-12-17")
        second = "아니 오늘 오후까지 주세요"
        turn(self.state, second, [intent("correction", "owner", second, "research", "deadline")])
        value = self.state["tasks"]["research"]["requirements"]["deadline"]
        self.assertEqual(value["text"], second)
        self.assertEqual(value["date"], "2026-12-16")

    def test_model_cannot_supply_forged_evidence(self):
        turn(self.state, "안녕", [intent("task_instruction", "freshman", "PPT 99장", "ppt", "slide_count")])
        self.assertNotIn("requirements", self.state["tasks"]["ppt"])

    def test_group_reply_order_and_extra_limit(self):
        msg = "다들 안녕하세요"
        turn(self.state, msg, [intent("greeting", "all", msg)], [
            {"speaker": "returning", "text": "반갑습니다~"},
            {"speaker": "freshman", "text": "잘 부탁드립니다!!"},
            {"speaker": "returning", "text": "막내 힘이 넘치네ㅋㅋ"},
            {"speaker": "freshman", "text": "또 답장합니다!!"},
            {"speaker": "job_seeker", "text": "안녕하세요."},
        ])
        speakers = [m["speaker"] for m in self.state["messages"] if m.get("speaker") in self.state["agents"]]
        self.assertEqual(speakers, ["returning", "freshman", "returning", "job_seeker"])

    def test_no_unrelated_examples(self):
        self.assertNotIn("대화 예시 (", style_guide("freshman", "밥 먹었어요?", self.state, situations=[]))


if __name__ == "__main__":
    unittest.main()
