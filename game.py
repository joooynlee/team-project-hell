"""Game state, turn logic and action processing."""

from copy import deepcopy
from math import ceil
from random import choice
from config import (
    AGENTS, TOPICS, TASKS,
    TOTAL_HOURS, HOURS_PER_TURN, INITIAL_ATMOSPHERE
)


# 게임 초기 상태
def new_game():
    return {
        'topic': choice(TOPICS),
        'elapsed_hours': 0,
        'turn': 0,
        'agents': deepcopy(AGENTS),
        'atmosphere': INITIAL_ATMOSPHERE,
        'tasks': {
            key: {**task, 'status': 'pending'}
            for key, task in TASKS.items()
        },
        'messages': [],
    }


# 게임 상태 계산
def remaining_hours(state):
    return max(0, TOTAL_HOURS - state['elapsed_hours'])


def d_day(state):
    remaining = remaining_hours(state)
    return f'D-{ceil(remaining / 24)}' if remaining else '마감'


def progress(state):
    return sum(
        task['weight']
        for task in state['tasks'].values()
        if task['status'] == 'done'
    )


def cooperation(state):
    return round(
        sum(agent['cooperation']
            for agent in state['agents'].values())
        / len(state['agents'])
    )


def is_finished(state):
    return remaining_hours(state) == 0 or progress(state) == 100


# 턴 진행
def advance_turn(state):
    if not is_finished(state):
        state['elapsed_hours'] = min(
            TOTAL_HOURS,
            state['elapsed_hours'] + HOURS_PER_TURN
        )
        state['turn'] += 1


# AI 행동 처리
def apply_actions(state, speaker, actions):
    if speaker not in state['agents']:
        return

    agent = state['agents'][speaker]

    for action in actions:
        action_type = action.get('type')
        task = state['tasks'].get(action.get('task'))
        task = state['tasks'].get(action.get('task'))
        if task is not None and task['owner'] != speaker:
            continue  # 자기 업무가 아니면 이 행동은 무시

        # 업무 시작
        if action_type == 'start_task':
            if task is not None and task['status'] != 'done':
                task['status'] = 'in_progress'

        # 업무 완료
        elif action_type == 'complete_task':
            if task is not None and task['status'] in ('in_progress', 'delayed'):
                task['status'] = 'done'
                task['completed_by'] = speaker
                task['quality'] = task_quality(agent)

        # 업무 지연
        elif action_type == 'delay_task':
            if task is not None and task['status'] != 'done':
                task['status'] = 'delayed'

        # 협조도 변화
        elif action_type == 'cooperation':
            agent['cooperation'] = max(
                0, min(100, agent['cooperation'] + action['delta'])
            )

        # 팀 분위기 변화
        elif action_type == 'atmosphere':
            state['atmosphere'] = max(
                0, min(100, state['atmosphere'] + action['delta'])
            )

# 사용자 최종 컨펍
def complete_leader_task(state, task_key):
    task = state['tasks'].get(task_key)
    if task is None or task['owner'] != 'leader' or task['status'] == 'done':
        return False
    # 최종 검토는 나머지 업무가 모두 끝나야 승인 가능
    if task_key == 'review' and any(
        t['status'] != 'done' for key, t in state['tasks'].items() if key != 'review'
    ):
        return False
    task['status'] = 'done'
    task['completed_by'] = 'leader'
    task['quality'] = LEADER_QUALITY
    return True
      