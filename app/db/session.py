"""SQLAlchemy 2 会话与引擎工厂。

连接串只来自环境变量 DATABASE_URL；单元测试用内存库覆盖。
"""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import load_settings


def build_engine(database_url: str | None = None) -> Engine:
    """按连接串创建引擎。"""
    url = database_url or load_settings().database_url
    return create_engine(url, future=True, pool_pre_ping=True)


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    """按引擎创建会话工厂。"""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_session() -> Iterator[Session]:
    """FastAPI 依赖：每请求一个会话。"""
    settings = load_settings()
    engine = build_engine(settings.database_url)
    factory = build_session_factory(engine)
    session = factory()
    try:
        yield session
    finally:
        session.close()
