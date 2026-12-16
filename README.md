# Devil’s Friend — 조별과제 지옥

학교 AI Practice Final Project · 기획 v0.3

사용자는 팀장으로서 새내기, 복학생, 취준생 AI와 대화하며 조별과제를 완성한다.

## 게임 규칙
- 게임 속 시간은 12월 16일 수요일 오전 10시에 시작해 12월 21일 월요일 오전 10시에 마감(120시간). 사용자 메시지마다 6시간 경과, 최대 20턴.
- AI 간 대화는 추가 시간을 소모하지 않음. 사용자 턴당 추가 AI 간 대화 최대 1회.
- 과제 주제 및 역할 자동 배정, 미완료 업무는 채팅으로 재배정 가능. 완료 업무 재작업 시 중복 기여도 금지.
- 채팅으로 기획·검토·피드백을 수행. 실제 파일 대신 품질 점수와 설명 표시.
- 업무 선후관계: 전체 기획 → 자료조사 → PPT → 발표 대본 → 최종 검토. 선행 업무 완료 전 착수/완료 불가.
- 진행률 100% 또는 시간 만료 시 종료. 최종 검토는 팀장 승인 후 완료.
- 성적: (품질 70% + 실제 기여도 균등성 30%) × 진행률/100.
- 취준생 최대 연속 잠수 3턴. 복학생의 가벼운 플러팅은 거절을 존중.

## 실행 (Python 3.11 이상 권장)
```bash
python -m venv .venv
```
Windows PowerShell: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`, 이어서 `.\.venv\Scripts\python.exe -m streamlit run app.py`.

화면에 Streamlit 1.68 이상 기능을 쓴다. 예전에 설치했다면 `pip install -r requirements.txt`를 다시 실행한다.

macOS/Linux:
```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

### API 키 설정
`.env.example`을 복사해 `.env`를 만들고 `OPENAI_API_KEY`, `OPENAI_MODEL`을 입력한다. `OPENAI_REASONING_EFFORT`(선택)는 none/low/medium 중 하나이며 낮을수록 빠르다. 키가 없으면 앱이 안내 메시지를 보여주고 멈춘다. Streamlit Cloud에서는 `.streamlit/secrets.toml`에 같은 이름으로 넣는다.

## 현재 구현 범위
- 초기 상태, 무작위 주제, 기본 역할, 카톡형 채팅 UI, 남은 시간·진행률 표시, 6시간 턴 및 마감, 재시작.
- 게임 로직: 업무 착수·완료·지연, 협조도·분위기 변화, 팀장 업무 완료 및 최종 검토 승인, 미완료 업무 재배정, 연속 잠수 턴 기록, 품질·기여도 균등성·성적 계산.
- `process_turn()`으로 채팅과 게임 상태를 연결.
- `llm.py`의 `request_chat()`으로 OpenAI Chat Completions(JSON 모드, 30초 제한)를 호출해 웹 UI에서 실제 AI 응답을 사용.
- `character_data/`의 JSON으로 캐릭터별 말투와 상황별 대화 예시를 프롬프트에 넣음. 세 캐릭터 모두 영상 자막의 말투를 분석해 상황에 맞게 각색한 예시.
- 웹 UI: 남은 시간·진행률 고정 헤더, 카톡형 단체 채팅(아래 '채팅 화면'), 사이드바(과제 정보·새 게임·팀원 현황), 최종 결과 화면.
- 선행 업무 검증 및 대기 이유 표시, 캐릭터별 시스템 프롬프트와 JSON 파싱 구현. 외부 요청 함수를 주입해 API 없이 테스트 가능.
- 미구현: 실제 AI 대화 품질 검증(프롬프트 조정), 추가 AI 간 대화, 완료 업무 재작업, 채팅 내용 기반 팀장 기여도 평가.

### 플레이 방법
1. 첫 채팅을 보내면 팀장이 전체 기획을 공유한 것으로 보고 전체 기획이 완료된다. 자료조사는 그 턴부터 시작할 수 있다.
2. 채팅으로 조원들에게 업무를 지시하고 피드백한다. 메시지 1회마다 게임 속 시간이 6시간 지난다.
3. 나머지 업무가 끝나면 채팅으로 최종 검토 승인을 알리고 결과를 확인한다. 또는 20턴을 모두 사용해 마감 결과를 확인한다.

담당자 변경, 업무 요구사항, 최종 검토 승인은 모두 채팅으로 하며 메시지마다 시간이 흐른다. 팀장 업무 품질은 임시 80점이다. 최종 검토는 팀장만 승인할 수 있다. `mock_agents.py`는 테스트에서 게임 로직을 검증하는 고정 응답이며 앱에서는 사용하지 않는다.

### 채팅 화면
- 상단 고정 헤더: 마감까지 남은 시간, 마감 날짜·시각, 사용한 턴, 과제 진행률. 채팅을 스크롤해도 위에 남는다.
- 말풍선: 조원은 왼쪽(아바타·이름·회색 말풍선), 팀장은 오른쪽 노란 말풍선. 시스템 알림은 가운데 작은 글씨로 표시한다.
- 시각과 날짜: 메시지 옆에 게임 속 시각을 표시하고, 날짜가 바뀌면 가로선 가운데에 날짜를 넣는다. 답장 시각은 팀장 메시지보다 새내기 1분, 복학생 3분, 취준생 7분 늦다.
- 안읽음 숫자: 보낸 메시지는 바로 올라가고, 옆에 아직 답하지 않은 조원 수(처음에는 3)가 붙는다. AI 응답이 오면 답장한 조원 순서대로 숫자가 하나씩 줄어든 뒤 답장이 뜬다. AI가 세 명의 답장을 한 번에 만들기 때문에 줄어드는 간격은 연출이다.
- 답장하지 않은 조원은 안 읽은 것으로 본다. 그 조원이 다음에 한마디라도 하면 그때까지의 숫자가 모두 사라진다.
- 메시지 내용은 HTML로 해석하지 않고 글자 그대로 표시한다.

## AI 응답 형식
`prompts.build_messages`는 캐릭터 규칙과 상태를 포함한 메시지를 생성하고, `agents.generate_responses(state, user_message, request=...)`는 주입된 요청 함수의 JSON 응답을 파싱한다. 실제 요청 함수는 `llm.request_chat`이다. 반환값은 조원별 응답 목록이며, `game.apply_actions`가 행동을 검증해 반영한다. 업무 관련 행동은 자기 업무에만 적용된다.

```python
[
    {
        'speaker': 'freshman',
        'text': '넵 팀장님!! PPT 시작할게요!',
        'actions': [
            {'type': 'start_task', 'task': 'ppt'},
            {'type': 'cooperation', 'delta': 5},
        ],
    },
]
```

| type | 필요한 값 | 규칙 |
|---|---|---|
| `start_task` | `task` | 아직 시작하지 않은 업무만 |
| `complete_task` | `task` | 진행 중이고, 업무 시간(`hours`)만큼 턴이 지나야 완료 |
| `delay_task` | `task` | 완료 전 업무만 |
| `cooperation` | `delta` | 정수, 한 번에 ±10까지 |
| `atmosphere` | `delta` | 정수, 한 번에 ±10까지 |

## 캐릭터 말투 데이터
JSON 파일만 고치면 다음 채팅부터 반영된다. 앱을 다시 실행할 필요 없다.

| 파일 | 내용 |
|---|---|
| `character_data/common.json` | `style_rules`: 세 조원 공통 말투 규칙 |
| `character_data/freshman.json` 등 | 파일 이름은 캐릭터 키(`freshman`, `returning`, `job_seeker`)와 같아야 함 |

캐릭터 파일 항목:
- `speech_patterns` 말투 특징, `common_expressions` 자주 쓰는 표현, `behavior_patterns` 행동 패턴, `avoid` 하지 않는 말투
- `examples`: `{"situation", "context", "response", "source"}` 목록. `source`는 참고한 영상 정보(없으면 `null`)

상황(`situation`): `greeting` 첫인사, `task_request` 업무 요청, `task_progress` 진행 확인, `excuse` 변명, `deadline` 마감 임박, `conflict` 갈등, `praise` 칭찬, `criticism` 지적, `small_talk` 잡담, `flirting` 복학생의 가벼운 플러팅.

`character_loader.py`가 플레이어 메시지의 키워드와 게임 상태(남은 24시간 이하)로 상황을 고르고, 캐릭터당 예시를 최대 3개만 프롬프트에 넣는다. 게임을 시작하면 각 캐릭터의 `greeting` 예시 중 하나가 채팅방에 미리 표시된다. 시간은 흐르지 않는다. 키워드는 `SITUATION_KEYWORDS`에서 수정한다. 파일이 없으면 `prompts.py`의 기본 성격 설정만 사용하고, JSON 문법이 틀리면 화면에 파일 이름과 함께 오류가 표시된다.

원본 영상 자막은 저장소에 올리지 않고, 분석한 말투 특징과 직접 작성한 예시만 저장한다.

## 점수 계산
- 업무 품질: 완료 시점의 능력치×0.6 + 협조도×0.4 (팀장 업무는 80 고정, 임시값).
- 전체 품질: 완료 업무 품질을 업무 비중으로 가중 평균.
- 기여도 균등성: 실제 완료한 사람 기준 기여도가 4명에게 고르게 나뉠수록 100, 한 명이 다 하면 0.
- 성적: (품질×0.7 + 균등성×0.3) × 진행률/100.

## 분업 제안
- `feature/ai-agents`, `feature/character-speech`: agents.py, prompts.py, llm.py, character_loader.py, character_data/ (AI 담당)
- `feature/game-ui`: game.py, app.py (게임/웹 담당)
- config.py 및 AI 응답 스키마는 합의 후 수정. main은 실행 가능한 버전 유지.

## 테스트
```bash
python -m unittest test_game.py test_agents.py test_character_loader.py test_live_turn.py -v
```

API 키는 Git에 올리지 않는다. 실제 결과물은 생성하지 않는 시뮬레이션이며, 캐릭터는 허구적 설정이다.


## v0.4 실제 AI 턴 개선
- 웹 앱은 `live_turn.process_live_turn`을 사용한다. 기존 `process_turn`과 mock 테스트는 유지한다.
- 첫 API 호출에서 명확한 플레이어 명령 및 조원별 행동/응답 여부를 판단한다. Python이 기존 담당자·선행 업무·시간 규칙을 검증하고 상태를 갱신한다. 두 번째 호출은 확정 상태를 바탕으로 대사만 작성한다. 답장할 사람이 없으면 두 번째 호출을 생략한다.
- 채팅 재배정 예: “취준생님은 발표 대본 맡아주세요. 복학생님은 PPT 맡아주세요.” 한 업무 한 담당자 원칙은 유지하며 협업 요청은 자동 재배정하지 않는다.
- “최종 검토 승인합니다”처럼 팀장 소유 업무의 명확한 승인은 채팅에서 처리한다. 전체 기획은 첫 채팅을 보내면 자동으로 완료된다. AI 업무는 팀장이 말만으로 완료할 수 없다.
- 구체적 요구사항은 업무별 최근 5개까지 남긴다. 착수 후 실제 work 턴만 누적하고 캐릭터별 무한 회피 한도를 둔다. 시스템 로그는 확정된 상태를 보여준다.
- 실제 파일이나 조사 결과는 생성하지 않는다. 자유 대사의 사실성은 프롬프트와 제한적인 필터로 개선하지만 완전한 의미 검증은 아니다. API 두 단계 모두 성공해야 턴을 저장한다.
- 새 테스트: `python -m unittest test_live_turn -v` (API 없이 주입한 응답으로 검증).


## Conversation quality (PDF playback regression)
- Planner returns evidence-backed `intents` in addition to commands and independent work decisions. Multiple topics and recipients are supported.
- Renderer prioritizes the newest user message. Python supplies direct status answers and simulated deliverable summaries on request; sharing is recorded only when the summary is shown. No real survey data/files are generated.
- Requirements are stored by field with latest corrections replacing older values. Relative deadlines use the simulated calendar starting 2026-12-16 10:00 (same as chat UI); no deadline penalties were added.
- Live style selection uses only matching examples and rotates by turn. Group messages preserve model order with at most one extra reply. Existing mock prompt path remains compatible.
- Run `python -m unittest discover -v`. New tests in `test_conversation.py` use injected responses, not a live API. Replay the seven PDF inputs with the real configured model to evaluate intent recognition and naturalness; schema/evidence validation does not prove semantic correctness.


## Gameplay depth (v0.5)
- Start by giving a concrete planning scope and explicitly approving planning in chat; greetings no longer complete planning. Example: "전체 기획은 이용 목적과 학습 영향 중심으로 조사하겠습니다. 전체 기획 완료합니다."
- Live workflow requires shared predecessor drafts, and explicit review gates block further work until approval. Commands: hold/resume/review_gate/accept/revise. Name the task explicitly. Example: "PPT 검토 후 대본으로 넘어가겠습니다", "PPT 검토 승인합니다". Revisions invalidate downstream versions and require sharing and approval again. Old chat cards remain snapshots.
- Drafts are reviewable simulated topic-specific outlines, not real research or PPT files. Actual empirical findings and citations are absent. Revision instructions are shown as history, not claimed to be implemented. Slide ranges use midpoint (4–20 slides supported). Relative due dates affect quality by 8 points when work completes late; 오전/오후/저녁/밤 mean noon/18:00/22:00/midnight respectively.
- Live-only balance: ability 80%, cooperation 20%; low-cooperation job seeker/returning student may need one extra work turn unless specifically directed; revision bonus capped at 100. Legacy mock engine and overall grading formula retained. Planning and final review quality remain fixed at 80.
- Renderer receives structured facts and writes natural chat; cards are separately grounded, with short fallback for missing or obviously inconsistent factual replies. Semantic validation remains limited. Unaddressed silence is not ghosting. No additional API calls.
- Run python -m unittest discover -v and replay PDF 7-1 before merging.
