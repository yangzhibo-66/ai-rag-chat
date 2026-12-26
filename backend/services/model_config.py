"""Account model settings shared by chat, retrieval and document OCR."""
from contextvars import ContextVar
from contextlib import contextmanager

from config import settings

_current_chat = ContextVar("current_chat_model", default=None)


def chat_config(cfg=None):
    return {
        "model": (getattr(cfg, "model", None) or settings.DEFAULT_MODEL or "").strip(),
        "base_url": (getattr(cfg, "base_url", None) or settings.OPENAI_BASE_URL or "").strip().rstrip("/"),
        "api_key": (getattr(cfg, "api_key", None) or settings.OPENAI_API_KEY or "").strip(),
    }


def embedding_config(cfg=None):
    return {
        "model": (getattr(cfg, "embedding_model", None) or settings.EMBEDDING_MODEL or "").strip(),
        "base_url": (getattr(cfg, "embedding_base_url", None) or settings.EMBEDDING_BASE_URL or "").strip().rstrip("/"),
        "api_key": (getattr(cfg, "embedding_api_key", None) or settings.DASHSCOPE_API_KEY or "").strip(),
        "dimension": getattr(cfg, "embedding_dimension", None) or settings.EMBEDDING_DIMENSION,
    }


def account_chat_config(user_id):
    from database import SessionLocal
    from models import UserAIConfig
    with SessionLocal() as db:
        cfg = db.query(UserAIConfig).filter_by(user_id=user_id).first()
        return chat_config(cfg)


@contextmanager
def use_account_chat(user_id):
    token = _current_chat.set(account_chat_config(user_id))
    try:
        yield
    finally:
        _current_chat.reset(token)


def current_chat_config():
    return _current_chat.get() or chat_config()


def require_embedding(user_id):
    from database import SessionLocal
    from models import UserAIConfig
    with SessionLocal() as db:
        cfg = db.query(UserAIConfig).filter_by(user_id=user_id).first()
        config = embedding_config(cfg)
    if not all(config.values()):
        raise ValueError("请先在设置页面填写嵌入模型名称、API Base URL、API Key 和向量维度")
    return config
