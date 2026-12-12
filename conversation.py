"""Conversation intent validation and small, explicitly simulated deliverables."""
import re
from datetime import datetime, timedelta

INTENTS = {
    "greeting", "small_talk", "personal_question", "status_question",
    "request_deliverable", "task_instruction", "correction", "complaint",
    "praise", "joke", "conflict", "other",
}
SLOTS = {"scope", "format", "deadline", "slide_count", "duration", "design", "feedback"}
STYLE = {
    "greeting": "greeting", "small_talk": "small_talk",
    "personal_question": "small_talk", "status_question": "task_progress",
    "request_deliverable": "task_request", "task_instruction": "task_request",
    "correction": "criticism", "complaint": "criticism", "praise": "praise",
    "joke": "small_talk", "conflict": "conflict",
}
STATUS = {"pending": "아직 시작 전", "in_progress": "진행 중", "delayed": "지연 중", "done": "완료"}
# Same simulated calendar as the chat UI branch; never use the real wall clock.
START = datetime(2026, 12, 16, 10)


def validate_intents(state, raw, message):
    """Resolve task owners in Python; only accept evidence from the current message."""
    result = []
    if not isinstance(raw, list):
        return result
    for item in raw[:12]:
        if not isinstance(item, dict):
            continue
        kind, evidence = item.get("type"), item.get("evidence")
        target, task = item.get("target"), item.get("task")
        if (not isinstance(kind, str) or kind not in INTENTS
                or not isinstance(evidence, str) or not evidence.strip()
                or evidence not in message or not isinstance(target, str)):
            continue
        if not isinstance(task, str) or task not in state["tasks"]:
            task = None
        if target == "owner":
            if task is None:
                continue
            target = state["tasks"][task]["owner"]
        if target not in {"all", *state["agents"]}:
            continue
        if kind in {"status_question", "request_deliverable"} and task:
            target = state["tasks"][task]["owner"]
            if target not in state["agents"]:
                continue
        clean = {"type": kind, "target": target, "task": task, "evidence": evidence}
        slot = item.get("slot")
        if isinstance(slot, str) and slot in SLOTS:
            clean["slot"] = slot
        if clean not in result:
            result.append(clean)
    return result


def for_speaker(intents, speaker):
    return [i for i in intents if i["target"] in (speaker, "all")]


def remember_requirements(state, intents):
    """Latest explicit requirement replaces the same field; raw evidence is retained."""
    now = START + timedelta(hours=state["elapsed_hours"])
    for intent in intents:
        if intent["type"] not in {"task_instruction", "correction"}:
            continue
        key, slot = intent["task"], intent.get("slot")
        if not key or not slot:
            continue
        evidence = intent["evidence"][:240]
        entry = {"text": evidence, "turn": state["turn"]}
        if slot == "deadline":
            match = re.search(r"(오늘|내일|모레)\s*(오전|오후|저녁|밤)?", evidence)
            if match:
                date = now.date() + timedelta(days={"오늘": 0, "내일": 1, "모레": 2}[match[1]])
                entry["date"] = str(date)
                entry["period"] = match[2] or ""
        state["tasks"][key].setdefault("requirements", {})[slot] = entry


def ensure_deliverables(state):
    """MVP: consistent simulated outlines, not fabricated empirical research."""
    outlines = {
        "planning": ("과제 목적과 역할 분담", "조사 범위 및 전체 일정"),
        "research": ("이용 실태 또는 현황 정리", "주요 원인과 영향 검토", "개선 방안 검토"),
        "ppt": ("문제 제기 및 조사 배경", "핵심 내용과 분석", "결론 및 개선 방안"),
        "script": ("도입과 주제 소개", "핵심 내용 설명", "결론 및 마무리"),
        "review": ("내용 흐름 검토", "누락된 근거와 형식 확인"),
    }
    for key, task in state["tasks"].items():
        if task["status"] != "done" or "deliverable" in task:
            continue
        points = list(outlines.get(key, ("핵심 내용 정리",)))
        # Use the known topic, not invented survey findings or citations.
        if key == "research" and "숏폼" in state["topic"]:
            points = ["이용 빈도와 시간대", "시청 목적", "학습 및 집중력 관련 쟁점"]
        elif key == "research" and "취업" in state["topic"]:
            points = ["취업 스트레스 요인", "일상과 학업에 미치는 영향", "지원 및 대처 방안"]
        elif key == "research" and "생성형 AI" in state["topic"]:
            points = ["학습 활용 방식", "학습 효과와 의존 위험", "교육 활용 기준"]
        task["deliverable"] = {
            "topic": state["topic"], "points": points,
            "requirements": {k: v["text"] for k, v in task.get("requirements", {}).items()},
            "limitation": "실제 조사 수치·출처는 없음",
            "shared": False,
        }


def factual_reply(state, speaker, intents):
    """Answer explicit status/share requests from state, not a model's guess.

    Returns text and task keys to mark shared only when the message is stored.
    """
    parts, shared = [], []
    for intent in for_speaker(intents, speaker):
        kind, key = intent["type"], intent["task"]
        if kind not in {"status_question", "request_deliverable"}:
            continue
        tasks = [(k, t) for k, t in state["tasks"].items()
                 if t["owner"] == speaker and (key is None or k == key)]
        for k, task in tasks:
            name = task["name"]
            if kind == "status_question":
                text = f"{name}은(는) {STATUS[task['status']]}입니다."
                if task["status"] == "done" and not task["deliverable"]["shared"]:
                    text = f"{name}은(는) 끝냈는데 아직 공유 전입니다."
            elif task["status"] != "done":
                text = f"{name}은(는) {STATUS[task['status']]}이라 완성본은 아직 없습니다."
            else:
                result = task["deliverable"]
                text = f"{name} 가상 결과 요약: " + ", ".join(result["points"]) + "."
                if result["requirements"]:
                    text += " 반영 요청: " + " / ".join(result["requirements"].values()) + "."
                text += " " + result["limitation"] + "."
                if k not in shared:
                    shared.append(k)
            if text not in parts:
                parts.append(text)
    if not parts:
        return "", shared
    prefix = {"freshman": "팀장님!! ", "returning": "팀장님, ", "job_seeker": ""}[speaker]
    return prefix + " ".join(parts), shared
