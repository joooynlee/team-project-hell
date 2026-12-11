"""Playable Streamlit prototype backed by the real LLM."""
from datetime import datetime, timedelta

import streamlit as st

from config import MAX_TURNS, HOURS_PER_TURN, TOTAL_HOURS
from game import (
    new_game, remaining_hours, progress, is_finished, complete_leader_task,
    quality, balance, grade, contributions,
)
from live_turn import process_live_turn
from character_loader import opening_messages
from llm import get_api_key, request_chat




def start_game():
    """새 게임 + 후니쓰들의 첫 인사 (시간은 흐르지 않음)."""
    state = new_game()
    state["messages"] += opening_messages(state)
    return state

AVATARS = {"freshman": "🐣", "returning": "😎", "job_seeker": "💼"}
WEEKDAYS = "월화수목금토일"


def day_label(when):
    return f"{when.year}년 {when.month}월 {when.day}일 {WEEKDAYS[when.weekday()]}요일"


def time_label(when):
    return f"{'오전' if when.hour < 12 else '오후'} {when.hour % 12 or 12}:{when.minute:02d}"

st.set_page_config(page_title="Devil’s Friend", page_icon="💬")
st.title("조별과제 지옥")
st.caption("Devil’s Friend · v0.4")

if not get_api_key():
    st.error("OPENAI_API_KEY가 없습니다. .env.example을 복사해 .env를 만들고 키와 모델 이름을 넣으세요.")
    st.stop()

if "game" not in st.session_state:
    st.session_state.game = start_game()
state = st.session_state.game
# 게임 속 시간은 채팅방을 만든 지금 시각부터 흐른다.
state.setdefault("started_at", datetime.now().replace(second=0, microsecond=0))
names = {"leader": "나 (팀장)", **{
    key: agent["name"] for key, agent in state["agents"].items()
}}
finished = is_finished(state)

with st.sidebar:
    st.header("과제 정보")
    st.write(state["topic"])
    if st.button("새 게임", key="restart"):
        st.session_state.game = start_game()
        st.rerun()

    st.subheader("팀원 현황")
    for key, agent in state["agents"].items():
        st.write(f"{AVATARS.get(key, '')} {agent['name']}")
        st.progress(agent["cooperation"], text=f"협조도 {agent['cooperation']}%")
        st.caption(f"능력치 {agent['ability']} · 연속 무응답 {agent['ghost_streak']}턴")

# 화면 스타일: 남은 시간·진행률 고정 헤더, 카톡식 날짜 구분선
header_bg = "#171614" if st.context.theme.type == "dark" else "#ffffff"  # Streamlit 기본 테마 배경색
st.html(f"""
<style>
/* 고정은 container를 감싸는 바깥 칸에 걸어야 동작한다 */
[data-testid="stLayoutWrapper"]:has(> .st-key-status_header) {{
    position: sticky;
    top: 3.75rem;  /* Streamlit 상단 메뉴 바로 아래 */
    z-index: 100;
    background-color: {header_bg};
    padding: 0.5rem 0 0.75rem;
    border-bottom: 1px solid rgba(128, 128, 128, 0.3);
}}
.date-divider {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin: 0.75rem 0;
    font-size: 0.85rem;
    opacity: 0.8;
}}
.date-divider::before, .date-divider::after {{
    content: "";
    flex: 1;
    border-top: 1px solid rgba(128, 128, 128, 0.4);
}}
.date-divider span {{
    padding: 0.2rem 0.9rem;
    border-radius: 999px;
    background-color: rgba(128, 128, 128, 0.15);
}}
</style>
""")
with st.container(key="status_header"):
    deadline = state["started_at"] + timedelta(hours=TOTAL_HOURS)
    st.subheader(f"마감까지 {remaining_hours(state)}시간")
    st.caption(
        f"마감 {deadline.month}월 {deadline.day}일 {WEEKDAYS[deadline.weekday()]}요일 "
        f"{time_label(deadline)} · {state['turn']} / {MAX_TURNS}턴 사용 · 채팅 1회 = {HOURS_PER_TURN}시간"
    )
    st.progress(progress(state), text=f"과제 진행률 {progress(state)}%")

shown_day, sent = None, 0
for msg in state["messages"]:
    # 팀장 채팅 1번 = 1턴. 몇 번째 턴의 메시지인지로 게임 속 날짜를 계산하고,
    # 날짜가 바뀌면 구분선을 넣는다.
    if msg["role"] == "user":
        sent += 1
    turn = max(0, sent - 1)
    day = (state["started_at"] + timedelta(hours=turn * HOURS_PER_TURN)).date()
    if day != shown_day:
        st.markdown(f'<div class="date-divider"><span>📅 {day_label(day)}</span></div>',
                    unsafe_allow_html=True)
        shown_day = day
    speaker = msg.get("speaker")
    if speaker == "system":
        st.caption(f"시스템 · {msg['content']}")
    elif msg["role"] == "user":
        with st.chat_message("user"):
            st.write(msg["content"])
    else:
        with st.chat_message("assistant", avatar=AVATARS.get(speaker, "🤖")):
            st.caption(names.get(speaker, "시스템"))
            st.write(msg["content"])

if finished:
    st.divider()
    st.subheader("최종 과제 결과")
    if progress(state) == 100:
        st.success("최종 검토 완료! 과제를 제출했습니다.")
    else:
        st.warning("마감 시간이 지났습니다. 완료된 업무만 평가에 반영합니다.")
    score = grade(state)
    cols = st.columns(3)
    cols[0].metric("최종 성적", f"{score} / 100")
    cols[1].metric("결과물 품질", f"{quality(state)} / 100")
    cols[2].metric("기여도 균등성", f"{balance(state)} / 100")
    st.caption("성적 = (품질 × 0.7 + 기여도 균등성 × 0.3) × 진행률 / 100")
    st.write("**개인별 완료 업무 비중**")
    for key, weight in contributions(state).items():
        st.progress(weight, text=f"{names[key]} · {weight}%")
    st.write("**업무별 결과**")
    for task in state["tasks"].values():
        if task["status"] == "done":
            owner = task.get("completed_by", task["owner"])
            st.write(f"{task['name']} · {names[owner]} · 품질 {task.get('quality', 0)}점")
        else:
            st.write(f"{task['name']} · 미완료")
    st.caption("실제 PPT 파일은 생성하지 않습니다. 팀장 업무 품질은 현재 80점 고정입니다.")
else:
    message = st.chat_input("팀원들에게 메시지를 보내세요")
    if message and message.strip():
        with st.spinner("팀원들이 메시지를 확인하고 있어요..."):
            # 팀장의 첫 채팅 = 전체 기획 공유. 이번 턴부터 자료조사를 시작할 수 있다.
            if complete_leader_task(state, "planning"):
                state["messages"].append({
                    "role": "assistant", "speaker": "system",
                    "content": "팀장이 전체 기획안을 공유했습니다 (전체 기획 완료)",
                })
            try:
                process_live_turn(state, message, request_chat)
            except Exception as exc:
                st.error(f"응답 처리 중 오류가 발생했습니다. 다시 시도해 주세요. ({exc})")
            else:
                st.rerun()
