"""Deterministic AI responses for API-free game tests."""
from game import turns_needed


def generate_responses(state, user_message):
    responses = []
    for speaker in state["agents"]:
        actions = []
        for key, task in state["tasks"].items():
            if task["owner"] != speaker:
                continue
            if task["status"] == "pending" or (
                task["status"] == "delayed" and task["started_turn"] is None
            ):
                actions.append({"type": "start_task", "task": key})
            elif task["status"] in ("in_progress", "delayed") and (
                state["turn"] + 1 - task["started_turn"] >= turns_needed(task)
            ):
                actions.append({"type": "complete_task", "task": key})
        text = "확인했어요."
        if actions:
            action = actions[0]
            name = state["tasks"][action["task"]]["name"]
            text = f"{name} 시작할게요!" if action["type"] == "start_task" else f"{name} 완료했어요!"
        responses.append({"speaker": speaker, "text": text, "actions": actions})
    return responses
