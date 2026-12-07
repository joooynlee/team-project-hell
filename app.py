"""Runnable UI starter. No LLM calls or real grading yet."""
import streamlit as st
from config import MAX_TURNS, HOURS_PER_TURN
from game import new_game, remaining_hours, d_day, progress, cooperation, is_finished, advance_turn

st.set_page_config(page_title='Devil’s Friend', page_icon='💬')
st.title('조별과제 지옥')
st.caption('Devil’s Friend · v0.3 개발용 프로토타입')
if 'game' not in st.session_state:
    st.session_state.game = new_game()
state = st.session_state.game

st.sidebar.header('과제 정보')
st.sidebar.write(state['topic'])
names = {'leader': '나 (팀장)', **{key: value['name'] for key, value in state['agents'].items()}}
for task in state['tasks'].values():
    st.sidebar.write(f"{task['name']} — {names[task['owner']]} ({task['weight']}%)")
if st.sidebar.button('새 게임'):
    st.session_state.game = new_game()
    st.rerun()

st.subheader(f'{d_day(state)} · {remaining_hours(state)}시간 남음')
st.caption(f"{state['turn']} / {MAX_TURNS}턴 사용 · 메시지 1회 = {HOURS_PER_TURN}시간")
for label, value in [('과제 진행률', progress(state)), ('팀원 협조도', cooperation(state)), ('팀 분위기', state['atmosphere'])]:
    st.progress(value, text=f'{label} {value}%')

st.info('개발용: 현재는 채팅 UI와 가상 시간만 동작합니다. AI 응답 및 업무 처리는 추후 연결합니다.')
for msg in state['messages']:
    with st.chat_message(msg['role']):
        st.write(msg['content'])
if is_finished(state):
    st.warning('게임 종료 — 성적 평가 기능은 구현 예정입니다.')
else:
    message = st.chat_input('팀원들에게 메시지를 보내세요')
    if message and message.strip():
        state['messages'].append({'role': 'user', 'content': message.strip()})
        advance_turn(state)
        state['messages'].append({'role': 'assistant', 'content': f'[개발용 시스템] {HOURS_PER_TURN}시간 경과. AI 응답은 아직 연결되지 않았습니다.'})
        st.rerun()
