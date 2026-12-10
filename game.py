"""Game state, turn logic and action processing."""

from copy import deepcopy
from math import ceil
from random import choice
from config import (
    AGENTS,
    TOPICS,
    TASKS,
    TOTAL_HOURS,
    HOURS_PER_TURN,
    INITIAL_ATMOSPHERE,
    MAX_GHOST_TURNS,
    TASK_DEPENDENCIES,
)

LEADER_QUALITY = 80  # 팀장 업무 품질 (임시 고정값)


def task_quality(agent):
    return round(agent['ability'] * 0.6 + agent['cooperation'] * 0.4)

# 게임 초기 상태
def new_game():
    return {
        "topic": choice(TOPICS),
        "elapsed_hours": 0,
        "turn": 0,
        "agents": {
            key: {**agent, "ghost_streak": 0} for key, agent in deepcopy(AGENTS).items()
        },
        "atmosphere": INITIAL_ATMOSPHERE,
        "tasks": {
            key: {**task, "status": "pending", "started_turn": None}
            for key, task in TASKS.items()
        },
        "messages": [],
    }


# 게임 상태 계산
def remaining_hours(state):
    return max(0, TOTAL_HOURS - state["elapsed_hours"])


def d_day(state):
    remaining = remaining_hours(state)
    return f"D-{ceil(remaining / 24)}" if remaining else "마감"


def progress(state):
    return sum(
        task["weight"] for task in state["tasks"].values() if task["status"] == "done"
    )


def cooperation(state):
    return round(
        sum(agent["cooperation"] for agent in state["agents"].values())
        / len(state["agents"])
    )


def is_finished(state):
    return remaining_hours(state) == 0 or progress(state) == 100


# 턴 진행
def advance_turn(state):
    if not is_finished(state):
        state["elapsed_hours"] = min(
            TOTAL_HOURS, state["elapsed_hours"] + HOURS_PER_TURN
        )
        state["turn"] += 1


def safe_delta(action):
    delta = action.get("delta", 0)  # 값이 없으면 0
    if not isinstance(delta, int):  # 숫자가 아니면 0 (변화 없음)
        return 0
    return max(-10, min(10, delta))  # 일단 +-10으로 제한했는데, 후에 재미를 위해 수정 가능


# 잠수 처리
def must_reply(state, speaker):
    """연속 잠수가 한도에 도달했으면 이번 턴은 반드시 답해야 한다."""
    return state["agents"][speaker]["ghost_streak"] >= MAX_GHOST_TURNS


def record_reply(state, speaker, replied):
    """답했으면 0으로 초기화, 잠수했으면 +1."""
    agent = state["agents"][speaker]
    agent["ghost_streak"] = 0 if replied else agent["ghost_streak"] + 1


# 업무 선후관계
def unmet_dependencies(state, task_key):
    """완료되지 않은 선행 업무의 키 목록."""
    return [
        key for key in TASK_DEPENDENCIES[task_key]
        if state["tasks"][key]["status"] != "done"
    ]


# 업무 소요 시간
def turns_needed(task):
    """업무 시간을 턴 수로 환산 (6시간 = 1턴, 8시간이면 2턴)."""
    return ceil(task["hours"] / HOURS_PER_TURN)


def can_complete(state, task):
    """착수 후 필요한 턴이 지났는지."""
    if task["started_turn"] is None:
        return False
    return state["turn"] - task["started_turn"] >= turns_needed(task)


# AI 행동 처리
def apply_actions(state, speaker, actions):
    if speaker not in state["agents"]:
        return

    agent = state["agents"][speaker]

    for action in actions:
        action_type = action.get("type")
        task_key = action.get("task")
        task = state["tasks"].get(task_key)
        if task is not None and task["owner"] != speaker:
            continue  # 자기 업무가 아니면 이 행동은 무시

        if action_type in ("start_task", "complete_task") and task is not None:
            if unmet_dependencies(state, task_key):
                continue
            # 최종 검토는 팀장만 승인한다.
            if task_key == "review":
                continue

        # 업무 시작: 대기 중이거나, 시작 전에 미뤄둔 업무
        if action_type == "start_task":
            if task is not None and (
                task["status"] == "pending"
                or (task["status"] == "delayed" and task["started_turn"] is None)
            ):
                task["status"] = "in_progress"
                task["started_turn"] = state["turn"]

        # 업무 완료
        elif action_type == "complete_task":
            if (
                task is not None
                and task["status"] in ("in_progress", "delayed")
                and can_complete(state, task)
            ):
                task["status"] = "done"
                task["completed_by"] = speaker
                task["quality"] = task_quality(agent)

        # 업무 지연
        elif action_type == "delay_task":
            if task is not None and task["status"] != "done":
                task["status"] = "delayed"

        # 협조도 변화
        elif action_type == "cooperation":
            agent["cooperation"] = max(
                0, min(100, agent["cooperation"] + safe_delta(action))
            )

        # 팀 분위기 변화
        elif action_type == "atmosphere":
            state["atmosphere"] = max(
                0, min(100, state["atmosphere"] + safe_delta(action))
            )


# 사용자 업무 완료
def complete_leader_task(state, task_key):
    if is_finished(state):
        return False
    task = state["tasks"].get(task_key)
    if task is None or task["owner"] != "leader" or task["status"] == "done":
        return False
    # 팀장 업무도 선행 업무가 완료된 후에만 완료 가능
    if unmet_dependencies(state, task_key):
        return False
    task["status"] = "done"
    task["completed_by"] = "leader"
    task["quality"] = LEADER_QUALITY
    return True


# 사용자 -> 팀원 재배정
def reassign_task(state, task_key, new_owner):
    if is_finished(state) or task_key == "review":
        return False  # 마감 후 수정 및 최종 검토 재배정 금지
    task = state["tasks"].get(task_key)
    if task is None or task["status"] == "done":
        return False  # 완료된 업무는 재배정 불가
    if new_owner != "leader" and new_owner not in state["agents"]:
        return False
    if task["owner"] == new_owner:
        return False  # 동일 담당자 선택으로 진행 상태를 초기화하지 않음
    task["owner"] = new_owner
    task["status"] = "pending"
    task['started_turn'] = None
    return True

# 점수 계산
def quality(state):
    """완료된 업무들의 품질 평균 (업무 비중으로 가중)."""
    done = [t for t in state["tasks"].values() if t["status"] == "done"]
    if not done:
        return 0
    total = sum(t["weight"] for t in done)
    return round(sum(t.get("quality", 0) * t["weight"] for t in done) / total)


def contributions(state):
    """사람별로 완료한 업무 비중의 합."""
    result = {"leader": 0, **{key: 0 for key in state["agents"]}}
    for t in state["tasks"].values():
        if t["status"] == "done":
            result[t.get("completed_by", t["owner"])] += t["weight"]
    return result


def balance(state):
    """기여도 균등성: 모두 똑같이 했으면 100, 한 명이 다 했으면 0."""
    shares = list(contributions(state).values())
    total = sum(shares)
    if total == 0:
        return 0
    even = total / len(shares)
    gap = sum(abs(s - even) for s in shares)
    return round(100 * (1 - gap / (2 * (total - even))))


def grade(state):
    """README 공식: (품질 70% + 기여도 균등성 30%) × 진행률/100."""
    return round((quality(state) * 0.7 + balance(state) * 0.3) * progress(state) / 100)


# 게임 턴 통합 처리
def process_turn(state, user_message, generate_responses):
    """메시지 한 번을 처리한다. 응답 생성 함수는 외부에서 전달한다."""
    user_message = user_message.strip()
    if is_finished(state) or not user_message:
        return state

    # AI는 현재 상태를 읽기만 한다. API 실패 시 시간도 흐르지 않는다.
    responses = generate_responses(deepcopy(state), user_message)
    if not isinstance(responses, list):
        raise ValueError("AI 응답은 목록이어야 합니다.")

    state["messages"].append({"role": "user", "content": user_message})
    # 마지막 턴도 6시간을 소모하며, 그 턴의 응답까지 반영한다.
    advance_turn(state)

    replied = set()
    for response in responses:
        if not isinstance(response, dict):
            continue
        speaker = response.get("speaker")
        text = response.get("text")
        if (
            not isinstance(speaker, str)
            or speaker not in state["agents"]
            or speaker in replied
            or not isinstance(text, str)
            or not text.strip()
        ):
            continue

        # 잘못된 행동은 건너뛰고, 같은 행동의 중복 적용은 막는다.
        actions = response.get("actions", [])
        valid_actions = []
        seen = set()
        if isinstance(actions, list):
            for action in actions:
                if not isinstance(action, dict):
                    continue
                kind = action.get("type")
                if kind in ("start_task", "complete_task", "delay_task"):
                    task = action.get("task")
                    if not isinstance(task, str) or task not in state["tasks"]:
                        continue
                    key = (kind, task)
                    clean = {"type": kind, "task": task}
                elif kind in ("cooperation", "atmosphere"):
                    delta = action.get("delta")
                    if type(delta) is not int:
                        continue
                    key = (kind, None)
                    clean = {"type": kind, "delta": delta}
                else:
                    continue
                if key not in seen:
                    valid_actions.append(clean)
                    seen.add(key)

        state["messages"].append({
            "role": "assistant",
            "speaker": speaker,
            "content": text.strip(),
        })
        apply_actions(state, speaker, valid_actions)
        replied.add(speaker)

    # 취준생은 연속 3턴까지 잠수 가능. 그 다음에는 최소한 답장을 남긴다.
    if "job_seeker" not in replied and must_reply(state, "job_seeker"):
        state["messages"].append({
            "role": "assistant",
            "speaker": "job_seeker",
            "content": "죄송해요. 이제 메시지 확인했어요.",
        })
        replied.add("job_seeker")

    for speaker in state["agents"]:
        record_reply(state, speaker, speaker in replied)

    return state
