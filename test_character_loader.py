import json
import tempfile
import unittest
from pathlib import Path

import character_loader as loader
from game import new_game
from prompts import PERSONAS, build_messages


class CharacterDataTests(unittest.TestCase):
    """character_data/ 실제 파일 검사. 데이터를 교체한 뒤에도 돌려본다."""

    def test_data_files_valid(self):
        for key in PERSONAS:
            with self.subTest(key=key):
                raw = json.loads((loader.DATA_DIR / f"{key}.json").read_text(encoding="utf-8-sig"))
                self.assertEqual(raw.get("character"), key)
                data = loader.load_character(key)
                self.assertTrue(data["examples"], f"{key}.json에 대화 예시가 없습니다.")
                for ex in data["examples"]:
                    self.assertIn(ex.get("situation"), loader.SITUATIONS, ex)
        self.assertTrue(loader.load_common_rules())

    def test_opening_messages(self):
        state = new_game()
        opening = loader.opening_messages(state)
        self.assertEqual(opening[0]["speaker"], "system")
        self.assertEqual([m["speaker"] for m in opening[1:]], list(state["agents"]))
        for msg in opening[1:]:
            greetings = [
                ex["response"] for ex in loader.load_character(msg["speaker"])["examples"]
                if ex["situation"] == "greeting"
            ]
            self.assertIn(msg["content"], greetings)
        self.assertEqual(state["turn"], 0)

    def test_prompt_includes_style(self):
        system = build_messages(new_game(), "자료조사 부탁해")[0]["content"]
        self.assertIn("공통 말투 규칙", system)
        for key in PERSONAS:
            self.assertIn(f"[{key}]", system)
        self.assertEqual(system.count("대화 예시 ("), len(PERSONAS))


class LoaderTests(unittest.TestCase):
    """임시 폴더로 바꿔서 파일이 없거나 깨졌을 때를 검사."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original = loader.DATA_DIR
        loader.DATA_DIR = Path(self.tmp.name)

    def tearDown(self):
        loader.DATA_DIR = self.original
        self.tmp.cleanup()

    def write(self, name, text, encoding="utf-8"):
        (loader.DATA_DIR / name).write_text(text, encoding=encoding)

    def test_missing_files(self):
        self.assertEqual(loader.load_character("freshman")["examples"], [])
        self.assertEqual(loader.load_common_rules(), [])
        self.assertEqual(loader.style_guide("freshman", "안녕"), "")
        # 데이터가 없어도 기존 성격 설정만으로 프롬프트를 만든다.
        system = build_messages(new_game(), "안녕")[0]["content"]
        self.assertIn("취준생 후니쓰", system)
        self.assertNotIn("대화 예시 (", system)

    def test_broken_json(self):
        self.write("freshman.json", '{"examples": [')
        with self.assertRaisesRegex(ValueError, "freshman.json"):
            loader.load_character("freshman")
        self.write("freshman.json", '{"examples": "넵"}')
        with self.assertRaisesRegex(ValueError, "examples"):
            loader.load_character("freshman")

    def test_bom_and_bad_examples(self):
        data = {"examples": [
            {"situation": "praise", "response": "헉 감사해요!!"},
            {"situation": "praise"},
            "넵",
        ]}
        self.write("freshman.json", json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
        self.assertEqual(len(loader.load_character("freshman")["examples"]), 1)


class SituationTests(unittest.TestCase):
    def test_keywords(self):
        self.assertEqual(loader.detect_situations("자료 조사 부탁 해요"), ["task_request"])
        self.assertIn("deadline", loader.detect_situations("마감 언제 까지야?"))
        self.assertEqual(loader.detect_situations("복학생 후니쓰 내일 시간 있어요?")[0], "flirting")
        self.assertEqual(loader.detect_situations("ㅇㅇ"), [])

    def test_game_state(self):
        state = new_game()
        self.assertEqual(loader.detect_situations("ㅇㅇ", state), [])  # 첫인사는 시작 메시지로 대신함
        state["turn"], state["elapsed_hours"] = 17, 102  # 이번 턴 후 12시간 남음
        self.assertIn("deadline", loader.detect_situations("ㅇㅇ", state))

    def test_select_examples(self):
        examples = [{"situation": s, "response": s} for s in ("greeting", "praise", "deadline", "small_talk")]
        picked = loader.select_examples(examples, ["deadline", "praise"])
        self.assertEqual([ex["situation"] for ex in picked], ["deadline", "praise", "greeting"])
        self.assertEqual(len(loader.select_examples(examples, [], limit=2)), 2)


if __name__ == "__main__":
    unittest.main()
