"""LLM API 키 로딩과 클라이언트 생성. 키는 .env 또는 Streamlit secrets에서 읽는다."""
import os

from dotenv import load_dotenv

# .env 파일 내용을 환경 변수로 불러온다. 터미널에 남아 있는 예전 값보다 .env를 우선한다.
load_dotenv(override=True)

API_KEY_NAME = 'OPENAI_API_KEY'
MODEL_NAME = 'OPENAI_MODEL'  # .env에서 찾을 변수 이름. 실제 모델 이름은 .env에 쓴다
REASONING_NAME = 'OPENAI_REASONING_EFFORT'  # 비워두면 모델 기본값(medium)

# 기존 get_api_key 안의 로직을 이름만 받도록 일반화
def get_setting(name):
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:  # secrets.toml이 없으면 오류가 나므로 None 처리
        return None


def get_api_key():
    return get_setting(API_KEY_NAME)


def get_client():
    key = get_api_key()
    if not key:
        raise RuntimeError('OPENAI_API_KEY가 없습니다. .env.example을 복사해 .env를 만들고 키를 넣으세요.')
    from openai import OpenAI
    return OpenAI(api_key=key)


def request_chat(messages):
    """agents.generate_responses에 넘길 요청 함수. messages -> JSON 문자열."""
    model = get_setting(MODEL_NAME)
    if not model:
        raise RuntimeError('OPENAI_MODEL이 없습니다. .env에 사용할 모델 이름을 넣으세요.')
    options = {}
    effort = get_setting(REASONING_NAME)
    if effort:  # 값이 있을 때만 보낸다 (추론 모델이 아니면 이 옵션에서 오류가 남)
        options['reasoning_effort'] = effort
    response = get_client().chat.completions.create(
        model=model,
        messages=messages,
        response_format={'type': 'json_object'},
        timeout=30,
        **options,
    )
    return response.choices[0].message.content
