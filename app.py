"""Playable Streamlit prototype backed by the real LLM."""
import html
import base64
import json
from pathlib import Path
import time
from datetime import datetime, timedelta

import streamlit as st
from gameplay import blocked

from config import MAX_TURNS, HOURS_PER_TURN, TOTAL_HOURS, AGENTS
from game import (
    new_game, remaining_hours, progress, is_finished, complete_leader_task,
    quality, balance, grade, contributions, LEADER_QUALITY,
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
ASSET_DIR = Path(__file__).parent / "assets"


def photo_path(key):
    """조원 사진 경로. 사진이 없으면 None (이모지로 대신 표시)."""
    path = ASSET_DIR / f"{key}.jpg"
    return path if key in AVATARS and path.is_file() else None


@st.cache_data
def encoded_photo(path, modified):
    """사진을 한 번만 읽어 base64로 바꿔 둔다. 사진 파일을 바꾸면 modified가 달라져 다시 읽는다."""
    return base64.b64encode(Path(path).read_bytes()).decode("ascii")


def avatar_css():
    """사진은 페이지 CSS에 조원당 한 번만 넣고, 말풍선은 클래스 이름으로만 가리킨다."""
    rules = []
    for key in AVATARS:
        path = photo_path(key)
        if path:
            data = encoded_photo(str(path), path.stat().st_mtime)
            rules.append(f'.avatar.photo-{key} {{ background-image: url("data:image/jpeg;base64,{data}"); '
                         'background-size: cover; background-position: center; }')
    return "\n".join(rules)


def avatar_html(key):
    if photo_path(key):
        return f'<div class="avatar photo-{key}"></div>'
    return f'<div class="avatar">{AVATARS.get(key, "🤖")}</div>'


def show_avatar(key):
    path = photo_path(key)
    if path:
        st.image(str(path), width=72)
    else:
        st.write(AVATARS[key])


WEEKDAYS = "월화수목금토일"
START_TIME = datetime(2026, 12, 16, 10, 0)  # 게임 속 시작 시각: 12월 16일 수요일 오전 10시


def day_label(when):
    return f"{when.year}년 {when.month}월 {when.day}일 {WEEKDAYS[when.weekday()]}요일"


def time_label(when):
    return f"{'오전' if when.hour < 12 else '오후'} {when.hour % 12 or 12}:{when.minute:02d}"


# 답장까지 걸리는 분: 새내기는 바로, 취준생은 한참 뒤에
REPLY_MINUTES = {"freshman": 1, "returning": 3, "job_seeker": 7}

# 전체 기획 전에 채팅 입력칸에 흐리게 보여 줄 예시. 입력칸이 비어 있을 때 Tab을 누르면 그대로 채워진다.
EXAMPLE_MESSAGE = "전체 기획은 이용 목적과 학습 영향 중심으로 조사하고 8장 PPT로 구성하겠습니다. 전체 기획 완료합니다."
TAB_FILL_HTML = """
<p style="font-size: 0.875rem; opacity: 0.6; margin: 0;">입력칸이 비어 있을 때 Tab 키를 누르면 예시 문장이 채워집니다.</p>
<script>
(() => {
  const example = EXAMPLE_JSON;
  // 화면이 다시 그려지면 이 스크립트가 또 실행될 수 있어서, 이전에 등록한 것을 지우고 하나만 남긴다.
  if (window.tabFillExample) document.removeEventListener("keydown", window.tabFillExample, true);
  window.tabFillExample = (event) => {
    const box = event.target;
    if (event.key !== "Tab" || event.shiftKey || event.isComposing
        || !box.matches?.('[data-testid="stChatInputTextArea"]')
        || box.value || box.placeholder !== example) return;
    event.preventDefault();
    // Streamlit 입력칸은 React가 관리하므로 값을 넣은 뒤 input 이벤트를 보내야 입력된 것으로 인식한다.
    const setValue = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set;
    setValue.call(box, example);
    box.dispatchEvent(new Event("input", { bubbles: true }));
  };
  document.addEventListener("keydown", window.tabFillExample, true);
})();
</script>
""".replace("EXAMPLE_JSON", json.dumps(EXAMPLE_MESSAGE, ensure_ascii=False))


def unread_counts(messages, members, read_now=()):
    """카톡 안읽음 숫자: 내 메시지 뒤로 아직 한마디도 안 한 조원 수.
    조원이 말을 하면 그 앞의 메시지를 모두 읽은 것으로 본다. read_now는 방금 읽은 조원."""
    counts, spoken = {}, set(read_now)
    for i in range(len(messages) - 1, -1, -1):
        msg = messages[i]
        if msg.get("speaker") in members:
            spoken.add(msg["speaker"])
        elif msg["role"] == "user":
            counts[i] = len(set(members) - spoken)
    return counts


def artifact_html(card):
    title = html.escape(card["name"])
    points = "".join(f"<li>{html.escape(p)}</li>" for p in card["points"])
    limit = html.escape(card["limitation"])
    history = "".join(f"<li>{html.escape(p)}</li>" for p in card.get("revision_history", []))
    revision = f"<small>수정 요청 이력</small><ul>{history}</ul>" if history else ""
    return (f'<div class="artifact"><strong>{title} · 가상 초안 v{card["version"]}</strong>'
            f'<ol>{points}</ol>{revision}<small>{limit}</small></div>')


def chat_html(messages, names, read_now=()):
    """메시지를 카톡처럼 말풍선 HTML로 만든다. 날짜가 바뀌면 구분선을 넣는다."""
    unread = unread_counts(messages, [key for key in names if key != "leader"], read_now)
    parts, shown_day, sent, turn, minutes = [], None, 0, 0, 0
    for i, msg in enumerate(messages):
        speaker = msg.get("speaker")
        # 팀장 채팅 1번 = 1턴. 턴이 바뀌면 그 턴 시작 시각부터 다시 센다.
        if msg["role"] == "user":
            sent += 1
        if max(0, sent - 1) != turn:
            turn, minutes = max(0, sent - 1), 0
        minutes += REPLY_MINUTES.get(speaker, 0)
        when = START_TIME + timedelta(hours=turn * HOURS_PER_TURN, minutes=minutes)
        if when.date() != shown_day:
            parts.append(f'<div class="date-divider">{day_label(when)}</div>')
            shown_day = when.date()

        text = html.escape(msg["content"]).replace("\n", "<br>")
        clock = f'<span class="chat-time">{time_label(when)}</span>'
        if speaker == "system":
            if "요구사항 기록:" not in msg["content"] and "작업 진행 (" not in msg["content"]:
                parts.append(f'<div class="chat-system">{text}</div>')
        elif msg["role"] == "user":
            badge = f'<span class="unread">{unread[i]}</span>' if unread[i] else ""
            parts.append(f'<div class="chat-row me"><div class="chat-meta">{badge}{clock}</div>'
                         f'<div class="bubble me">{text}</div></div>')
        else:
            parts.append(
                f'<div class="chat-row">{avatar_html(speaker)}'
                f'<div class="chat-body"><div class="chat-name">{names.get(speaker, "")}</div>'
                f'<div class="chat-line"><div class="bubble">{text}</div>{clock}</div>'
                + "".join(artifact_html(card) for card in msg.get("artifacts", [])) + '</div></div>'
            )
    return "".join(parts)

st.set_page_config(page_title="TEAM PROJECT HELL · 조별과제 지옥", page_icon="💬")


@st.dialog("HOW TO PLAY · 게임 방법", width="large")
def how_to_play():
    st.subheader("당신은 조별과제 팀장입니다.")
    st.write("세 명의 후니쓰와 함께 5일 안에 과제를 완수하세요. 의욕 넘치는 새내기, 경험을 과신하는 복학생, 취업 준비가 우선인 취준생이 당신의 조원입니다.")
    descriptions = {"freshman": "열정은 만점, 경험은 부족", "returning": "훈수와 잡담, 자신감은 넘침", "job_seeker": "실력은 있지만 연락이 어려움"}
    for key, col in zip(AGENTS, st.columns(3)):
        with col:
            show_avatar(key)
            st.markdown(f"**{AGENTS[key]['name']}**")
            st.caption(descriptions[key])
    st.markdown("### 게임 규칙")
    st.write(f"마감까지 {TOTAL_HOURS}시간 · 채팅 1회당 {HOURS_PER_TURN}시간 · 최대 {MAX_TURNS}턴")
    st.write("기획을 확정하고 조원에게 구체적인 업무를 지시하세요. 결과물을 공유받고 필요하면 수정하거나 재배정한 뒤 최종 검토를 완료하세요.")
    st.write("완성도, 결과물 품질, 기여도 균등성으로 성적이 결정됩니다.")
    if st.button("메뉴로 돌아가기"):
        st.rerun()


@st.dialog("CREDITS · 제작 정보")
def credits():
    st.subheader("TEAM PROJECT HELL · 조별과제 지옥")
    st.write("AI Practice Final Project · Devil’s Friend")
    st.write("Streamlit · OpenAI API")
    st.caption("빠더너스의 문상훈 부캐에서 영감을 받은 비공식 교육용 팬메이드 시뮬레이션입니다. 실제 인물의 발언이 아닙니다.")
    if st.button("메뉴로 돌아가기"):
        st.rerun()


def title_screen():
    art = ASSET_DIR / "title.webp"
    data = encoded_photo(art, art.stat().st_mtime)
    st.html("""
    <style>
    [data-testid="stAppViewContainer"]:has(.st-key-title_screen),
    [data-testid="stApp"]:has(.st-key-title_screen) { background: #050d32; }
    [data-testid="stApp"]:has(.st-key-title_screen) header { background: #050d32; color: white; }
    .stMainBlockContainer:has(.st-key-title_screen) {
        max-width: min(100%, 1672px, calc((100svh - 4rem) * 1672 / 941));
        padding: max(3.75rem, (100svh - min(100vw, 1672px) * 941 / 1672) / 2) 0 0;
    }
    .st-key-title_screen { position: relative; }
    .st-key-title_screen img { display: block; width: 100%; }
    /* Coordinates are percentages of the 1672 × 941 artwork. */
    .st-key-title_screen .stButton { width: 100%; height: 100%; }
    .st-key-title_screen > [class*="st-key-title_"] {
        position: absolute; left: 3%; width: 26%; height: 11%; max-width: none;
    }
    .st-key-title_screen .st-key-title_start { top: 59.5%; transform: rotate(-3deg); }
    .st-key-title_screen .st-key-title_help { top: 73%; transform: rotate(-2deg); }
    .st-key-title_screen .st-key-title_credits { top: 85%; transform: rotate(-1deg); }
    .st-key-title_screen .stButton button {
        width: 100%; height: 100%; min-height: 0; padding: 0;
        background: transparent; border: none; transform: skew(-18deg);
    }
    .st-key-title_screen .stButton button p { opacity: 0; }
    .st-key-title_screen .stButton button:is(:hover, :focus-visible) {
        background: #fff3; outline: 3px solid white; box-shadow: 0 0 18px #ffdc56;
    }
    .st-key-title_screen .stButton button:active { background: #0003; }
    </style>
    """)
    with st.container(key="title_screen", gap=None):
        st.html(f'<img src="data:image/webp;base64,{data}" alt="TEAM PROJECT HELL · 조별과제 지옥 · 빌런들과 함께하는 최악의 팀플 생존기">')
        start = st.button("START GAME", key="title_start")
        help_requested = st.button("HOW TO PLAY", key="title_help")
        show_credits = st.button("CREDITS", key="title_credits")
    if start:
        if not get_api_key():
            st.error("OPENAI_API_KEY 설정이 필요합니다.")
        else:
            st.session_state.game = start_game()
            st.rerun()
    elif help_requested:
        how_to_play()
    elif show_credits:
        credits()


if "game" not in st.session_state:
    title_screen()
    st.stop()

st.title("조별과제 지옥")
st.caption("Devil’s Friend · v0.6")

if not get_api_key():
    st.error("OPENAI_API_KEY가 없습니다. .env.example을 복사해 .env를 만들고 키와 모델 이름을 넣으세요.")
    st.stop()

state = st.session_state.game
names = {"leader": "나 (팀장)", **{
    key: agent["name"] for key, agent in state["agents"].items()
}}
finished = is_finished(state)

with st.sidebar:
    st.header("과제 정보")
    st.write(state["topic"])
    if st.button("새 게임", key="restart"):
        del st.session_state.game
        st.rerun()

    st.subheader("업무 현황")
    st.caption("채팅으로 기획 완료, 공유 요청, 검토 승인, 보류·재개·수정을 지시하세요.")
    for key, task in state["tasks"].items():
        draft = task.get("deliverable", {})
        label = {"pending": "대기", "in_progress": "진행 중", "delayed": "지연", "done": "완료"}[task["status"]]
        if task.get("held"):
            label = "보류"
        elif task["status"] == "done" and task["owner"] != "leader":
            label = "공유 완료" if draft.get("shared") else "공유 대기"
            if draft.get("shared") and task.get("review_required") and not task.get("review_approved"):
                label = "검토 대기"
        with st.expander(f"{task['name']} · {label}"):
            st.caption(names[task["owner"]])
            if blocked(state, key):
                st.caption("선행 대기: " + ", ".join(state["tasks"][k]["name"] for k in blocked(state, key)))
            for value in task.get("requirements", {}).values():
                st.write(value["text"])
            if task.get("late"):
                st.warning("요청 기한 초과")
    with st.expander("업무 기록"):
        for msg in state["messages"]:
            if msg.get("speaker") == "system":
                st.caption(msg["content"])

    st.subheader("팀원 현황")
    for key, agent in state["agents"].items():
        show_avatar(key)
        st.write(agent["name"])
        st.progress(agent["cooperation"], text=f"협조도 {agent['cooperation']}%")
        st.caption(f"능력치 {agent['ability']} · 연속 무응답 {agent['ghost_streak']}턴")

# 화면 스타일: 남은 시간·진행률 고정 헤더, 카톡식 날짜 구분선과 말풍선
dark = st.context.theme.type == "dark"
header_bg = "#171614" if dark else "#ffffff"  # Streamlit 기본 테마 배경색
bubble_bg = "#2D2B27" if dark else "#F0F2F6"  # 조원 말풍선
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
    margin: 1rem 0;
    font-size: 0.8rem;
    opacity: 0.65;
}}
.date-divider::before, .date-divider::after {{
    content: "";
    flex: 1;
    border-top: 1px solid rgba(128, 128, 128, 0.4);
}}
.chat-row {{
    display: flex;
    gap: 0.6rem;
    margin: 0.7rem 0;
}}
.chat-row.me {{
    justify-content: flex-end;
    align-items: flex-end;
}}
.avatar {{
    flex-shrink: 0;
    width: 2.6rem;
    height: 2.6rem;
    border-radius: 40%;
    background-color: {bubble_bg};
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.4rem;
}}
.chat-body {{
    min-width: 0;
    max-width: 75%;
}}
.chat-name {{
    font-size: 0.8rem;
    opacity: 0.75;
    margin-bottom: 0.25rem;
}}
.chat-line {{
    display: flex;
    align-items: flex-end;
    gap: 0.4rem;
}}
.bubble {{
    padding: 0.5rem 0.85rem;
    border-radius: 1rem;
    border-top-left-radius: 0.25rem;
    background-color: {bubble_bg};
    line-height: 1.5;
    overflow-wrap: anywhere;
}}
.bubble.me {{
    max-width: 75%;
    border-top-left-radius: 1rem;
    border-top-right-radius: 0.25rem;
    background-color: #FEE500;  /* 카톡 노란 말풍선 */
    color: #191919;
}}
.chat-time {{
    flex-shrink: 0;
    font-size: 0.7rem;
    opacity: 0.6;
    white-space: nowrap;
}}
.chat-meta {{
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 0.1rem;
}}
.unread {{
    font-size: 0.75rem;
    font-weight: 700;
    line-height: 1;
    color: #F2B705;  /* 카톡 안읽음 숫자 */
}}
.artifact {{
    border: 1px solid rgba(128,128,128,.35);
    border-radius: .7rem;
    padding: .7rem;
    margin: .4rem 0;
    overflow-wrap: anywhere;
}}
.artifact li {{ margin: .25rem 0; }}
.chat-system {{
    text-align: center;
    font-size: 0.8rem;
    opacity: 0.65;
    margin: 0.6rem 0;
}}
{avatar_css()}
</style>
""")
with st.container(key="status_header"):
    deadline = START_TIME + timedelta(hours=TOTAL_HOURS)
    st.subheader(f"마감까지 {remaining_hours(state)}시간")
    st.caption(
        f"마감 {deadline.month}월 {deadline.day}일 {WEEKDAYS[deadline.weekday()]}요일 "
        f"{time_label(deadline)} · {state['turn']} / {MAX_TURNS}턴 사용 · 채팅 1회 = {HOURS_PER_TURN}시간"
    )
    st.progress(progress(state), text=f"과제 진행률 {progress(state)}%")
    # 마감까지 흘러간 시간 비율. 과제 진행률보다 높으면 일정이 밀리고 있다는 뜻이다.
    pressure = round(100 * (TOTAL_HOURS - remaining_hours(state)) / TOTAL_HOURS)
    st.progress(pressure, text=f"마감 압박 {pressure}%")

chat_box = st.empty()  # 답장을 기다리는 동안 이 자리를 다시 그린다
chat_box.html(chat_html(state["messages"], names))
planning_open = state["tasks"]["planning"]["status"] != "done"
if planning_open and not finished:
    st.html(TAB_FILL_HTML, unsafe_allow_javascript=True)

if finished:
    st.divider()
    st.subheader("최종 과제 결과")
    if progress(state) == 100:
        st.success("최종 검토 완료! 과제를 제출했습니다.")
    else:
        st.warning("마감 시간이 지났습니다. 완료된 업무만 평가에 반영합니다.")
    score = grade(state)
    letter = next((label for cutoff, label in [(95,"A+"),(90,"A"),(85,"B+"),(80,"B"),(75,"C+"),(70,"C"),(60,"D")] if score >= cutoff), "F")
    with st.container(border=True):
        st.caption("DEVIL’S FRIEND · FINAL REPORT")
        st.title(f"{letter} · {score}점")
        st.progress(progress(state), text=f"과제 완성도 {progress(state)}%")
        st.write("조별과제 생존 성공!" if progress(state) == 100 else "마감 실패: 미완료 업무가 남았습니다.")
        if contributions(state)["leader"] > 40:
            st.warning("팀장에게 업무 부담이 집중되었습니다.")
        if quality(state) < 65:
            st.info("결과물의 품질 개선과 구체적인 피드백이 필요합니다.")
        if balance(state) >= 85 and progress(state) == 100:
            st.success("업무를 비교적 균등하게 분담했습니다.")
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
    st.caption(f"실제 PPT 파일은 생성하지 않습니다. 결과물은 가상 초안이며 팀장 업무 품질은 {LEADER_QUALITY}점 고정입니다.")
    if st.button("다시 조별과제 시작하기", type="primary", use_container_width=True):
        del st.session_state.game
        st.rerun()
else:
    message = st.chat_input(EXAMPLE_MESSAGE if planning_open else "팀원들에게 메시지를 보내세요")
    if message and message.strip():
        before = len(state["messages"])
        # 보낸 메시지를 바로 띄운다. 아직 아무도 안 읽어서 안읽음 숫자가 조원 수만큼 붙는다.
        chat_box.html(chat_html(state["messages"] + [{"role": "user", "content": message.strip()}], names))
        try:
            process_live_turn(state, message, request_chat)
        except Exception as exc:
            chat_box.html(chat_html(state["messages"], names))
            st.error(f"응답 처리 중 오류가 발생했습니다. 다시 시도해 주세요. ({exc})")
        else:
            # 답장한 조원 순서대로 안읽음 숫자를 하나씩 지운 다음 답장을 한꺼번에 띄운다.
            # 답장하지 않은 조원은 안 읽은 것으로 남아, 나중에 말할 때까지 숫자가 유지된다.
            new = state["messages"][before:]
            readers = sorted({m["speaker"] for m in new if m.get("speaker") in state["agents"]},
                             key=REPLY_MINUTES.get)
            waiting = state["messages"][:before] + [m for m in new if m.get("speaker") not in state["agents"]]
            for count in range(1, len(readers) + 1):
                time.sleep(0.6)
                chat_box.html(chat_html(waiting, names, read_now=readers[:count]))
            time.sleep(0.4)
            st.rerun()
