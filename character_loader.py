"""캐릭터 말투 데이터(character_data/*.json)를 읽고 상황에 맞는 대화 예시를 고른다.

JSON 파일만 고치면 다음 채팅부터 바로 반영된다 (매 요청마다 새로 읽음).
"""
import json
import random
from pathlib import Path

from config import HOURS_PER_TURN, TOTAL_HOURS

DATA_DIR = Path(__file__).parent / "character_data"
MAX_EXAMPLES = 3     # 캐릭터당 프롬프트에 넣을 대화 예시 수
DEADLINE_HOURS = 24  # 이번 턴 이후 남은 시간이 이 이하이면 마감 임박으로 본다
OPENING_NOTICE = "조별과제 채팅방이 생성되었습니다. 과제 주제 및 역할이 자동 배정되었습니다."

# 플레이어 메시지에 이 단어가 있으면 해당 상황으로 본다 (띄어쓰기 무시).
# 위에 있는 상황의 예시가 먼저 선택된다.
SITUATION_KEYWORDS = {
    "flirting": ["시간있", "커피", "밥먹", "연락처", "불편", "부담스러"],
    "conflict": ["싸우", "짜증", "그만", "왜그래", "화났"],
    "criticism": ["별로", "다시해", "이게뭐", "실망", "왜이렇게", "제대로"],
    "praise": ["잘했", "고마", "최고", "수고", "멋지"],
    "excuse": ["왜안", "아직도", "늦", "잠수", "답장"],
    "deadline": ["마감", "언제까지", "오늘까지", "내일까지", "급해", "빨리"],
    "task_progress": ["어디까지", "진행", "됐어", "다했", "상황"],
    "task_request": ["부탁", "맡아", "해줘", "해주세요", "담당"],
    "greeting": ["안녕", "반가", "처음", "하이"],
    "small_talk": ["밥", "날씨", "주말", "뭐해", "피곤", "학식"],
}
SITUATIONS = tuple(SITUATION_KEYWORDS)

LIST_FIELDS = ("speech_patterns", "common_expressions", "behavior_patterns", "avoid", "examples")
STYLE_FIELDS = (
    ("speech_patterns", "말투"),
    ("common_expressions", "자주 쓰는 표현"),
    ("behavior_patterns", "행동 패턴"),
    ("avoid", "하지 않는 것"),
)


def _read_json(name):
    """파일이 없으면 None. JSON 문법이 틀리면 파일 이름과 함께 ValueError."""
    path = DATA_DIR / name
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))  # 메모장 BOM 허용
    except json.JSONDecodeError as exc:
        raise ValueError(f"{name} JSON 형식 오류: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{name}의 최상위는 {{ }} 객체여야 합니다.")
    return data


def load_character(key):
    """character_data/<key>.json. 파일이 없으면 모든 항목이 빈 목록."""
    data = _read_json(f"{key}.json") or {}
    result = {}
    for field in LIST_FIELDS:
        value = data.get(field) or []
        if not isinstance(value, list):
            raise ValueError(f"{key}.json의 {field}는 [ ] 목록이어야 합니다.")
        result[field] = value
    result["examples"] = [
        ex for ex in result["examples"]
        if isinstance(ex, dict) and isinstance(ex.get("response"), str) and ex["response"].strip()
    ]
    return result


def load_common_rules():
    """character_data/common.json의 공통 말투 규칙 목록."""
    rules = (_read_json("common.json") or {}).get("style_rules") or []
    if not isinstance(rules, list):
        raise ValueError("common.json의 style_rules는 [ ] 목록이어야 합니다.")
    return [str(rule) for rule in rules]


def detect_situations(user_message, state=None):
    """메시지 키워드와 게임 상태로 현재 상황 목록을 추정한다."""
    text = user_message.replace(" ", "")
    found = [
        situation for situation, words in SITUATION_KEYWORDS.items()
        if any(word in text for word in words)
    ]
    if state is not None:
        hours_left = TOTAL_HOURS - state["elapsed_hours"] - HOURS_PER_TURN
        if hours_left <= DEADLINE_HOURS and "deadline" not in found:
            found.append("deadline")
    return found


def select_examples(examples, situations, limit=MAX_EXAMPLES):
    """상황이 맞는 예시를 먼저, 모자라면 파일 앞쪽 예시로 채운다."""
    chosen = []
    for situation in situations:
        chosen += [ex for ex in examples if ex.get("situation") == situation and ex not in chosen]
    chosen += [ex for ex in examples if ex not in chosen]
    return chosen[:limit]


def style_guide(key, user_message, state=None, situations=None):
    """프롬프트에 넣을 한 캐릭터의 말투 설명과 대화 예시. 데이터가 없으면 빈 문자열."""
    data = load_character(key)
    lines = [
        f"{title}: " + " / ".join(str(item) for item in data[field])
        for field, title in STYLE_FIELDS if data[field]
    ]
    if situations is None:
        examples = select_examples(data["examples"], detect_situations(user_message, state))
    else:
        # Live turn: only relevant examples, rotate by turn, at most two.
        matches = [ex for ex in data["examples"] if ex.get("situation") in situations]
        offset = (state or {}).get("turn", 0) % len(matches) if matches else 0
        examples = (matches[offset:] + matches[:offset])[:2]
    if examples:
        lines.append("대화 예시 (말투만 참고하고 문장은 새로 쓸 것):")
        lines += [
            f"- [{ex.get('situation', '')}] {ex.get('context', '')} → {ex['response']}"
            for ex in examples
        ]
    return "\n".join(lines)


def opening_messages(state):
    """게임 시작 때 채팅방에 미리 와 있는 메시지. 캐릭터마다 greeting 예시 중 하나를 고른다."""
    messages = [{"role": "assistant", "speaker": "system", "content": OPENING_NOTICE}]
    for key in state["agents"]:
        greetings = [
            ex["response"] for ex in load_character(key)["examples"]
            if ex.get("situation") == "greeting"
        ]
        if greetings:
            messages.append({"role": "assistant", "speaker": key, "content": random.choice(greetings)})
    return messages
