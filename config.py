"""Shared game settings (planning v0.3)."""
DEADLINE_DAYS = 5
HOURS_PER_TURN = 6
TOTAL_HOURS = DEADLINE_DAYS * 24
MAX_TURNS = TOTAL_HOURS // HOURS_PER_TURN
MAX_GHOST_TURNS = 3
INITIAL_ATMOSPHERE = 60
AGENTS = {
    'freshman': {'name': '새내기 후니쓰', 'cooperation': 80, 'ability': 35},
    'returning': {'name': '복학생 후니쓰', 'cooperation': 50, 'ability': 65},
    'job_seeker': {'name': '취준생 후니쓰', 'cooperation': 15, 'ability': 85},
}
TOPICS = ['생성형 AI가 대학 교육에 미치는 영향', '대학생의 숏폼 콘텐츠 이용 실태', '대학생의 취업 스트레스와 해결 방안']
TASKS = {
    'planning': {'name': '전체 기획', 'owner': 'leader', 'weight': 15, 'hours': 2},
    'research': {'name': '자료조사 및 분석', 'owner': 'job_seeker', 'weight': 25, 'hours': 8},
    'ppt': {'name': 'PPT 제작', 'owner': 'freshman', 'weight': 25, 'hours': 6},
    'script': {'name': '발표 대본 작성', 'owner': 'returning', 'weight': 25, 'hours': 4},
    'review': {'name': '최종 검토', 'owner': 'leader', 'weight': 10, 'hours': 2},
}

# 업무별 선행 조건 (MVP: 직렬 진행).
TASK_DEPENDENCIES = {
    'planning': (),
    'research': ('planning',),
    'ppt': ('research',),
    'script': ('ppt',),
    'review': ('planning', 'research', 'ppt', 'script'),
}
