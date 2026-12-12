"""Small, reviewable in-game drafts. Never invent empirical results or sources."""
import re

TOPIC_POINTS = {
    "숏폼": [
        ("이용 빈도와 시간대", "하루 이용 시간과 이용 횟수를 나누어 비교할 조사 문항을 구성"),
        ("시청 목적", "오락·정보 탐색·휴식 등 목적별 응답 항목을 분리"),
        ("학습과 집중력", "학습 중 시청 여부와 자기보고 집중도 사이의 관계를 검토할 가설 설정"),
        ("이용 관리", "알림 제한과 학습 시간 중 사용 제한을 개선 방안 후보로 제시"),
    ],
    "생성형 AI": [
        ("학습 활용 방식", "요약·번역·아이디어 탐색과 과제 대필을 구분하는 조사 문항 구성"),
        ("학습 효과", "이해도와 과제 수행 시간의 변화를 검토할 가설 설정"),
        ("의존 위험", "검증 없는 답변 사용과 출처 오류 사례를 검토 항목으로 선정"),
        ("교육 활용 기준", "AI 활용 공개와 결과 교차 검증을 개선 방안 후보로 제시"),
    ],
    "취업": [
        ("취업 스트레스 요인", "채용 불확실성·경제 부담·준비 시간 등 요인을 구분"),
        ("일상과 학업", "수면·학습 시간·대인관계의 변화를 검토할 조사 문항 구성"),
        ("지원 제도", "교내 상담 및 취업 지원 이용 여부를 확인할 항목 선정"),
        ("대처 방안", "지원 일정 관리와 상담 접근성 개선을 검토할 후보로 제시"),
    ],
}


def slide_count(requirements):
    text = requirements.get("slide_count", {}).get("text", "")
    match = re.search(r"(\d+)\s*(?:[~–\-]\s*(\d+)\s*)?장", text)
    if not match:
        return 8
    first, second = int(match[1]), int(match[2] or match[1])
    return max(4, min(20, (first + second) // 2))


def create_draft(state, key, task):
    topic = state["topic"]
    pairs = next((v for k, v in TOPIC_POINTS.items() if k in topic), [
        ("조사 범위", "대상과 핵심 질문 정의"), ("주요 쟁점", "쟁점별 근거 수집 계획"),
        ("한계", "표본과 출처 확인"), ("개선 방안", "대안 비교")])
    req = task.get("requirements", {})
    if key == "ppt":
        n = slide_count(req)
        middle = [(a, b) for a, b in pairs]
        sections = [("표지", topic), ("연구 목적", "핵심 조사 질문과 대상")]
        candidates = middle + [("조사 방법", "공식 통계 및 문헌 검토 계획"),
                               ("자료의 한계", "통계 수치·출처 미확보")]
        for i in range(n - 4):
            if i < len(candidates):
                sections.append(candidates[i])
            else:
                a, b = middle[(i - len(candidates)) % len(middle)]
                sections.append((a + " 보충 검토", b))
        sections += [("결론", "검토한 쟁점과 개선 방안 정리"), ("참고자료", "실제 공식 출처 확인 필요")]
        points = [f"{i}. {a}: {b}" for i, (a, b) in enumerate(sections, 1)]
    elif key == "research":
        points = [f"{a}: {b}" for a, b in pairs]
        points.append("출처 검증: 공식기관 원자료와 조사 연도 확인 필요 (미확보)")
    elif key == "script":
        points = [f"도입: 안녕하세요. 오늘은 {topic}에 대해 말씀드리겠습니다."]
        points += [f"{a}: {b}한 내용을 검토 대상으로 삼았습니다." for a, b in pairs]
        points.append("마무리: 검증된 자료를 바탕으로 결론을 보완하겠습니다.")
    else:
        points = ["과제 주제: " + topic, "역할 및 조사 범위 확인"]
    quality = task.get("quality", 80)
    limitations = ["실제 조사 수치·출처는 없음"]
    if quality < 65:
        limitations.append("설명과 근거 연결이 부족해 팀장 검토 필요")
    if task.get("late"):
        limitations.append("요청 기한 초과")
    return {"topic": topic, "points": points, "requirements": {k: v["text"] for k, v in req.items()},
            "limitation": " / ".join(limitations), "shared": False,
            "revision_history": list(task.get("revision_history", [])),
            "quality": quality, "version": 1 + len(task.get("revision_history", []))}
