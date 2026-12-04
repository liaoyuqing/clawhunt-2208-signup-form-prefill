"""pytest 夹具。

用内存 SQLite 建库建表，灌入虚构测试数据，
并把会员档案来源替换成带虚构数据的接口桩。
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.clients.crm_profile import CrmProfileStub
from app.api.deps import get_db_session
from app.main import create_app
from app.models.base import Base
from app.models.event import (
    ACCESS_LEVEL_CLOSED_DOOR,
    ACCESS_LEVEL_PUBLIC,
    STATUS_ENDED,
    STATUS_ONGOING,
    Event,
)
from app.models.signup import EventSignup

NOW = datetime(2026, 12, 4, 2, 0, tzinfo=timezone.utc)

MEMBER_ID = "member-0001"
OTHER_MEMBER_ID = "member-0002"
CLOSED_DOOR_MEMBER_ID = "member-0003"

# 虚构会员档案（全部为测试用假数据）。
# 刻意带上联系方式，用来证明它们绝不会进入响应体。
PROFILES: dict[str, dict[str, str]] = {
    MEMBER_ID: {
        "real_name": "测试会员甲",
        "company_name": "虚构科技有限公司",
        "job_title": "产品经理",
        "industry": "智能制造",
        "phone": "13800138000",
        "email": "member.one@example.invalid",
        "wechat": "wx_test_member_one",
    },
    OTHER_MEMBER_ID: {
        "real_name": "测试会员乙",
        "company_name": "虚构信息技术有限公司",
        "job_title": "运营总监",
        "industry": "企业服务",
        "phone": "13900139000",
        "email": "member.two@example.invalid",
        "wechat": "wx_test_member_two",
    },
    CLOSED_DOOR_MEMBER_ID: {
        "real_name": "测试会员丙",
        "company_name": "虚构供应链有限公司",
        "job_title": "创始人",
        "industry": "供应链",
        "phone": "13700137000",
        "email": "member.three@example.invalid",
        "wechat": "wx_test_member_three",
    },
}


@pytest.fixture()
def session_factory():
    """数据库会话工厂。

    默认用内存 SQLite（零依赖、随时可跑）；
    设置环境变量 TEST_DATABASE_URL 时改连真实库（PostgreSQL 16 等），
    并按 DB_SCHEMA 建独立 schema，测完由调用方清理。
    """
    test_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    schema = os.environ.get("DB_SCHEMA", "").strip()
    if test_url:
        engine = create_engine(test_url, future=True, pool_pre_ping=True)
        if schema:
            with engine.begin() as connection:
                connection.exec_driver_sql(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
            with engine.connect() as connection:
                connection.exec_driver_sql(f'SET search_path TO "{schema}"')
                connection.commit()
    else:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
    if test_url:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
    yield factory
    engine.dispose()


def make_event(
    event_id: str,
    title: str,
    access_level: str = ACCESS_LEVEL_PUBLIC,
    status: str = STATUS_ONGOING,
    capacity: int = 0,
    allow_waitlist: bool = False,
    signup_close_at: datetime | None = None,
    event_end_at: datetime | None = None,
    custom_questions: list | None = None,
) -> Event:
    """构造一条虚构活动。"""
    return Event(
        id=event_id,
        org_id="org-test",
        site_id="site-test",
        created_by="pytest",
        title=title,
        access_level=access_level,
        status=status,
        capacity=capacity,
        allow_waitlist=allow_waitlist,
        signup_close_at=signup_close_at,
        event_end_at=event_end_at,
        notice="报名须知：活动开始前 10 分钟到场签到，迟到超过 15 分钟不予入场。",
        consent_text="报名资料将提供给活动主办方用于签到与统计",
        custom_questions=custom_questions if custom_questions is not None else [],
    )


@pytest.fixture()
def db(session_factory) -> Session:
    """灌入虚构数据后返回会话。"""
    session = session_factory()
    public_event = make_event("event-public-001", "会员开放日")
    closed_event = make_event(
        "event-closed-001", "闭门产业对接会", access_level=ACCESS_LEVEL_CLOSED_DOOR
    )
    closed_event_signed = make_event(
        "event-closed-002", "闭门会（已报名者）", access_level=ACCESS_LEVEL_CLOSED_DOOR
    )
    closed_event_full = make_event(
        "event-closed-003",
        "闭门会（已满员）",
        access_level=ACCESS_LEVEL_CLOSED_DOOR,
        capacity=1,
    )
    closed_event_signed.custom_questions = [
        {"id": "q1", "type": "text", "label": "希望对接的资源类型", "required": True,
         "max_length": 100},
        {"id": "q2", "type": "single", "label": "参会身份", "required": True,
         "options": ["企业决策人", "业务负责人"]},
    ]
    ended_event = make_event(
        "event-ended-001", "已结束的沙龙", status=STATUS_ENDED,
    )
    closed_event_deadline = make_event(
        "event-closed-004", "闭门会（已截止）", access_level=ACCESS_LEVEL_CLOSED_DOOR,
        signup_close_at=NOW - timedelta(days=1),
    )
    many_questions_event = make_event("event-questions-001", "自定义问题演示场")
    many_questions_event.custom_questions = [
        {"id": f"q{index + 1}", "type": "text", "label": f"第 {index + 1} 题",
         "required": False, "max_length": 50}
        for index in range(8)
    ]
    session.add_all([
        public_event,
        closed_event,
        closed_event_signed,
        closed_event_full,
        ended_event,
        closed_event_deadline,
        many_questions_event,
    ])
    session.add_all([
        EventSignup(
            id="signup-0001", org_id="org-test", site_id="site-test",
            created_by="pytest", event_id="event-closed-002",
            member_id=CLOSED_DOOR_MEMBER_ID, status="signed",
        ),
        EventSignup(
            id="signup-0002", org_id="org-test", site_id="site-test",
            created_by="pytest", event_id="event-closed-003",
            member_id=OTHER_MEMBER_ID, status="signed",
        ),
    ])
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def client(session_factory, db) -> TestClient:
    """带虚构档案桩的 TestClient。"""
    app = create_app()
    app.state.profile_provider = CrmProfileStub(profiles=PROFILES)

    def _override() -> Session:
        return db

    app.dependency_overrides[get_db_session] = _override
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    """已认证请求头（桩模式：头值即 member_id）。"""
    return {"X-Member-Id": MEMBER_ID}
