"""Deterministic, dependency-aware AI responses for API-free tests."""
from game import turns_needed, unmet_dependencies

REPLIES = {
    "freshman": ("넵넵!! {name} 시작할게요!", "팀장님!! {name} 완료했어요!", "넵! 확인했어요ㅎㅎ"),
    "returning": ("{name}은 제가 맡을게요.", "{name} 끝냈어요. 확인해 주세요.", "네, 알겠습니다."),
    "job_seeker": ("{name}부터 진행하겠습니다.", "{name} 완료했습니다.", "확인했습니다."),
}


def generate_responses(state, user_message):
    responses = []
    for speaker in state["agents"]:
        actions = []
        lines = []
        start, done, idle = REPLIES[speaker]
        for key, task in state["tasks"].items():
            if task["owner"] != speaker or task["status"] == "done":
                continue
            blocked = unmet_dependencies(state, key)
            if blocked:
                names = ", ".join(state["tasks"][k]["name"] for k in blocked)
                lines.append(f"{names} 완료 후 {task['name']} 진행할게요.")
                continue
            if task["status"] == "pending" or (
                task["status"] == "delayed" and task["started_turn"] is None
            ):
                actions.append({"type": "start_task", "task": key})
                lines.append(start.format(name=task["name"]))
            elif task["status"] in ("in_progress", "delayed") and (
                task["started_turn"] is not None
                and state["turn"] + 1 - task["started_turn"] >= turns_needed(task)
            ):
                actions.append({"type": "complete_task", "task": key})
                lines.append(done.format(name=task["name"]))
        responses.append({"speaker": speaker, "text": " ".join(lines) or idle, "actions": actions})
    return responses
