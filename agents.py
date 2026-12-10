"""Prepare and parse structured character responses without an API key."""
import json

from prompts import build_messages


def parse_responses(raw):
    """Parse the JSON envelope. Game logic validates the individual actions."""
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("AI 응답이 올바른 JSON이 아닙니다.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("responses"), list):
        raise ValueError("AI 응답에 responses 목록이 필요합니다.")
    responses = data["responses"]
    if len(responses) > 3:
        raise ValueError("조원 응답은 최대 3개입니다.")
    return responses


def generate_responses(state, user_message, request=None):
    """request(messages) -> JSON string. Inject a fake request for offline tests."""
    if request is None:
        raise RuntimeError("실제 LLM 요청 함수는 API 연동 단계에서 연결합니다.")
    return parse_responses(request(build_messages(state, user_message)))
