"""Initial state and pure turn logic; AI/work processing is not implemented yet."""
from copy import deepcopy
from math import ceil
from random import choice
from config import AGENTS, TOPICS, TASKS, TOTAL_HOURS, HOURS_PER_TURN, INITIAL_ATMOSPHERE


def new_game():
    return {
        'topic': choice(TOPICS), 'elapsed_hours': 0, 'turn': 0,
        'agents': deepcopy(AGENTS), 'atmosphere': INITIAL_ATMOSPHERE,
        'tasks': {key: {**task, 'status': 'pending'} for key, task in TASKS.items()},
        'messages': [],
    }


def remaining_hours(state):
    return max(0, TOTAL_HOURS - state['elapsed_hours'])


def d_day(state):
    remaining = remaining_hours(state)
    return f'D-{ceil(remaining / 24)}' if remaining else '마감'


def progress(state):
    return sum(task['weight'] for task in state['tasks'].values() if task['status'] == 'done')


def cooperation(state):
    return round(sum(agent['cooperation'] for agent in state['agents'].values()) / len(state['agents']))


def is_finished(state):
    return remaining_hours(state) == 0 or progress(state) == 100


def advance_turn(state):
    if not is_finished(state):
        state['elapsed_hours'] = min(TOTAL_HOURS, state['elapsed_hours'] + HOURS_PER_TURN)
        state['turn'] += 1
