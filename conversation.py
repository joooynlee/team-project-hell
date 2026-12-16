"""Conversation intent validation and small, explicitly simulated deliverables."""
import re
from datetime import datetime, timedelta
from artifacts import create_draft

INTENTS = {
    "greeting", "small_talk", "personal_question", "status_question",
    "request_deliverable", "task_instruction", "correction", "complaint",
    "praise", "joke", "conflict", "other",
}
SLOTS = {"scope", "format", "deadline", "slide_count", "duration", "design", "feedback", "sources"}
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
    for key, task in state["tasks"].items():
        if task["status"] == "done" and "deliverable" not in task:
            task["deliverable"] = create_draft(state, key, task)


def reply_facts(state, speaker, intents):
    facts = []
    for intent in for_speaker(intents, speaker):
        kind, key = intent["type"], intent["task"]
        if kind not in {"status_question", "request_deliverable"}:
            continue
        for k, task in state["tasks"].items():
            if task["owner"] != speaker or (key is not None and k != key):
                continue
            fact = {"task": k, "name": task["name"], "status": task["status"],
                    "shared": task.get("deliverable", {}).get("shared", False),
                    "send": kind == "request_deliverable" and task["status"] == "done",
                    "requested": kind}
            if fact not in facts:
                facts.append(fact)
    return facts


def fallback_reply(speaker, facts):
    """Short grounded character-specific fallback; card carries the actual content."""
    names = {"planning": "기획", "research": "자료조사", "ppt": "PPT", "script": "대본", "review": "검토"}
    casual = speaker == "returning"  # 복학생은 팀장에게도 반말
    text = []
    for fact in facts:
        name = names[fact["task"]]
        if fact["send"]:
            line = {"freshman": f"{name} 완성했습니다!! 한번 봐주세요ㅎㅎ",
                    "returning": f"{name} 정리했어~ 한번 봐봐ㅋㅋ",
                    "job_seeker": f"{name} 끝냈습니다. 정리한 내용 보냅니다."}[speaker]
        elif fact["status"] == "done" and casual:
            line = f"{name} 끝냈어. " + ("이미 공유했어." if fact["shared"] else "아직 공유 전이야.")
        elif fact["status"] == "done":
            tail = "이미 공유했어요." if fact["shared"] else "아직 공유 전이에요."
            line = f"{name} 끝냈습니다. {tail}"
        elif casual:
            line = f"{name} " + {"pending": "아직 시작 전이야.", "in_progress": "지금 진행 중이야.",
                                 "delayed": "조금 밀렸어."}[fact["status"]]
        else:
            desc = {"pending": "아직 시작 전", "in_progress": "지금 진행 중", "delayed": "조금 지연된 상태"}[fact["status"]]
            line = f"{name} {desc}입니다."
        text.append(line)
    return " ".join(dict.fromkeys(text))
