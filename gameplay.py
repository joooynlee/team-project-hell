"""Live-only workflow controls. Legacy mock game rules remain unchanged."""
from config import TASK_DEPENDENCIES
from conversation import START
from datetime import datetime, timedelta

LABELS = {"planning": "기획", "research": "자료조사", "ppt": "PPT", "script": "대본", "review": "최종 검토"}


def blocked(state, key):
    """A downstream job needs the actual shared version, not just a done flag."""
    result = []
    for dep in TASK_DEPENDENCIES[key]:
        task = state["tasks"][dep]
        if (task["status"] != "done" or
                (task["owner"] != "leader" and not task.get("deliverable", {}).get("shared")) or
                task.get("review_required") and not task.get("review_approved")):
            result.append(dep)
    return result


def control(state, key, kind, evidence):
    """Return a confirmed event, or None if the requested transition is invalid."""
    task = state["tasks"][key]
    name = LABELS[key]
    if kind == "hold" and task["status"] != "done":
        task["held"] = True
        return f"{name} 작업 보류"
    if kind == "resume" and task.get("held"):
        task["held"] = False
        return f"{name} 작업 재개 허용"
    if kind == "review_gate" and key != "review":
        task["review_required"] = True
        task["review_approved"] = False
        return f"{name} 검토 승인 대기"
    if kind == "accept" and task["status"] == "done" and (
            task["owner"] == "leader" or task.get("deliverable", {}).get("shared")):
        task["review_approved"] = True
        return f"{name} 검토 승인"
    if kind == "revise" and key != "review" and task["owner"] != "leader" and (
            task["status"] == "done" and task.get("deliverable", {}).get("shared")):
        history = task.setdefault("revision_history", [])
        if evidence in history:
            return None
        history.append(evidence[:240])
        task["previous_quality"] = task.get("quality", 0)
        # Reopen the requested job and invalidate dependent work on the old version.
        affected = {key}
        for child, deps in TASK_DEPENDENCIES.items():
            if any(dep in affected for dep in deps):
                affected.add(child)
        for child in affected:
            item = state["tasks"][child]
            item.update(status="pending", started_turn=None, review_approved=False)
            for field in ("work_ticks", "defer_streak", "deliverable", "quality", "completed_by", "late"):
                item.pop(field, None)
        task["review_required"] = True
        task["held"] = False
        return f"{name} 수정 요청 · 후속 업무 재검토 필요"
    return None


def extra_ticks(state, key, directed):
    """Low cooperation costs time unless the player gives a useful specific instruction."""
    task = state["tasks"][key]
    speaker = task["owner"]
    agent = state["agents"][speaker]
    if speaker == "job_seeker" and agent["cooperation"] < 35 and not directed:
        return 2
    if speaker == "returning" and agent["cooperation"] < 60 and not directed:
        return 1
    return 0


def finish_quality(state, key):
    task = state["tasks"][key]
    agent = state["agents"][task["owner"]]
    quality = round(agent["ability"] * .8 + agent["cooperation"] * .2)
    if task["owner"] == "freshman" and not task.get("directed"):
        quality -= 8
    if task.get("revision_history"):
        quality = max(quality, min(85, task.get("previous_quality", quality) + 8))
    deadline = task.get("requirements", {}).get("deadline", {})
    if deadline.get("date"):
        hour = {"오전": 12, "오후": 18, "저녁": 22, "밤": 24}.get(deadline.get("period"), 24)
        try:
            due = datetime.fromisoformat(deadline["date"]) + timedelta(hours=hour)
            task["late"] = START + timedelta(hours=state["elapsed_hours"]) > due
        except ValueError:
            task["late"] = False
    if task.get("late"):
        quality -= 8
    task["quality"] = max(0, min(100, quality))
