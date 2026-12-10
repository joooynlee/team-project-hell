"""Playable Streamlit prototype backed by the real LLM."""
import streamlit as st

from config import MAX_TURNS, HOURS_PER_TURN
from game import (
    new_game, remaining_hours, d_day, progress, cooperation, is_finished,
    complete_leader_task, reassign_task, quality, balance,
    grade, contributions, unmet_dependencies,
)
from live_turn import process_live_turn
from character_loader import opening_messages
from llm import get_api_key, request_chat




def start_game():
    """새 게임 + 후니쓰들의 첫 인사 (시간은 흐르지 않음)."""
    state = new_game()
    state["messages"] += opening_messages(state)
    return state

STATUS = {
    "pending": "대기", "in_progress": "진행 중",
    "delayed": "지연", "done": "완료",
}
AVATARS = {"freshman": "🐣", "returning": "😎", "job_seeker": "💼"}

st.set_page_config(page_title="Devil’s Friend", page_icon="💬")
st.title("조별과제 지옥")
st.caption("Devil’s Friend · v0.4")

if not get_api_key():
    st.error("OPENAI_API_KEY가 없습니다. .env.example을 복사해 .env를 만들고 키와 모델 이름을 넣으세요.")
    st.stop()

if "game" not in st.session_state:
    st.session_state.game = start_game()
state = st.session_state.game
names = {"leader": "나 (팀장)", **{
    key: agent["name"] for key, agent in state["agents"].items()
}}
finished = is_finished(state)

with st.sidebar:
    st.header("과제 정보")
    st.write(state["topic"])
    if st.button("새 게임", key="restart"):
        # 이전 게임의 업무 재배정 위젯도 초기화한다.
        for key in list(st.session_state):
            if key.startswith("owner_"):
                del st.session_state[key]
        st.session_state.game = start_game()
        st.rerun()

    st.subheader("업무 현황")
    for key, task in state["tasks"].items():
        st.write(f"**{task['name']} ({task['weight']}%)**")
        st.caption(f"{names[task['owner']]} · {STATUS[task['status']]}")
        if task.get("notes"):
            st.caption("요구사항: " + " / ".join(task["notes"]))
        if task["status"] == "done":
            st.caption(f"가상 결과물 품질 {task.get('quality', 0)}점")
        if finished or task["status"] == "done":
            continue

        blocked = unmet_dependencies(state, key)
        if blocked:
            waiting = ", ".join(state["tasks"][k]["name"] for k in blocked)
            st.caption(f"선행 업무 대기: {waiting}")

        if task["owner"] == "leader":
            if st.button(
                "최종 검토 승인" if key == "review" else "내 업무 완료",
                key=f"complete_{key}", disabled=bool(blocked),
            ):
                if complete_leader_task(state, key):
                    state["messages"].append({
                        "role": "assistant", "speaker": "system",
                        "content": f"{task['name']} 완료 처리",
                    })
                    st.rerun()

        if key != "review":
            options = [owner for owner in names if owner != task["owner"]]
            new_owner = st.selectbox(
                "새 담당자", options, index=None,
                placeholder="담당자 선택", format_func=names.__getitem__,
                key=f"owner_{key}_{task['owner']}",
            )
            if st.button("재배정", key=f"assign_{key}", disabled=new_owner is None):
                if reassign_task(state, key, new_owner):
                    task.pop("work_ticks", None)
                    task.pop("defer_streak", None)
                    state["messages"].append({
                        "role": "assistant", "speaker": "system",
                        "content": f"{task['name']} → {names[new_owner]} 재배정",
                    })
                    st.rerun()

    st.subheader("팀원 현황")
    for key, agent in state["agents"].items():
        st.write(f"{AVATARS.get(key, '')} {agent['name']}")
        st.progress(agent["cooperation"], text=f"협조도 {agent['cooperation']}%")
        st.caption(f"능력치 {agent['ability']} · 연속 무응답 {agent['ghost_streak']}턴")

st.subheader(f"{d_day(state)} · {remaining_hours(state)}시간 남음")
st.caption(f"{state['turn']} / {MAX_TURNS}턴 사용 · 채팅 1회 = {HOURS_PER_TURN}시간")
for label, value in [
    ("과제 진행률", progress(state)),
    ("팀원 협조도", cooperation(state)),
    ("팀 분위기", state["atmosphere"]),
]:
    st.progress(value, text=f"{label} {value}%")

st.subheader("조별과제 단체 채팅")
st.caption("채팅으로 담당자 변경, 업무 요구사항 및 팀장 업무 완료를 지시할 수 있습니다. 시스템 메시지가 실제 게임 상태입니다.")
for msg in state["messages"]:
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
            try:
                process_live_turn(state, message, request_chat)
            except Exception as exc:
                st.error(f"응답 처리 중 오류가 발생했습니다. 다시 시도해 주세요. ({exc})")
            else:
                st.rerun()
