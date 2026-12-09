"""LLM API 키 로딩과 클라이언트 생성. 키는 .env 또는 Streamlit secrets에서 읽는다."""
import os

from dotenv import load_dotenv

load_dotenv()  # .env 파일 내용을 환경 변수로 불러온다

API_KEY_NAME = 'OPENAI_API_KEY'


def get_api_key():
    key = os.getenv(API_KEY_NAME)
    if key:
        return key
    try:
        import streamlit as st
        return st.secrets.get(API_KEY_NAME)
    except Exception:  # secrets.toml이 없으면 오류가 나므로 None 처리
        return None


def get_client():
    key = get_api_key()
    if not key:
        raise RuntimeError('OPENAI_API_KEY가 없습니다. .env.example을 복사해 .env를 만들고 키를 넣으세요.')
    from openai import OpenAI
    return OpenAI(api_key=key)