"""命令行小工具：打印一份报名表单响应样例。

用法：
  python -m app.cli --seed-demo --member-id member-demo-001
  python -m app.cli --event-id <活动 id> [--member-id <会员 id>]
输出为 JSON（不含任何联系方式），便于人工核对响应结构。
活动与报名记录从当前数据库读取（连接串来自 --database-url 或 DATABASE_URL 环境变量），
默认指向内存 SQLite。带 --seed-demo 时会先建表并写入一条虚构活动（id=demo-event-001）
与一份虚构会员档案（档案里故意带联系方式，用来演示它们不会进入响应），
便于一条命令看到成功响应；活动不存在时打印错误体并以退出码 1 结束。
"""
from __future__ import annotations

import argparse
import json

from app.clients.crm_profile import CrmProfileStub
from app.db.session import build_engine, build_session_factory
from app.domain.signup.errors import SignupError
from app.models.base import Base
from app.models.event import ACCESS_LEVEL_PUBLIC, STATUS_ONGOING, Event
from app.repositories.event_repo import EventRepository
from app.repositories.signup_repo import SignupRepository
from app.services.signup_form_service import SignupFormService

DEMO_EVENT_ID = "demo-event-001"
DEMO_MEMBER_ID = "member-demo-001"

# 虚构演示档案：联系方式字段刻意存在，用于演示它们不会出现在响应里。
DEMO_PROFILE: dict[str, dict[str, str]] = {
    DEMO_MEMBER_ID: {
        "real_name": "演示会员",
        "company_name": "虚构演示企业",
        "job_title": "演示岗位",
        "industry": "演示行业",
        "phone": "13800138000",
        "email": "demo.member@example.invalid",
        "wechat": "wx_demo_member",
    }
}


def build_parser() -> argparse.ArgumentParser:
    """命令行参数。"""
    parser = argparse.ArgumentParser(prog="app.cli")
    parser.add_argument("--event-id", default=DEMO_EVENT_ID, help="活动 id")
    parser.add_argument("--member-id", default="", help="会员 id；留空表示未认证")
    parser.add_argument("--database-url", default="", help="数据库连接串，默认读环境变量")
    parser.add_argument("--seed-demo", action="store_true", help="先建表并写入虚构演示数据")
    return parser


def seed_demo_event(session, engine) -> None:
    """建表并写入一条虚构演示活动（已存在则不重复写）。"""
    Base.metadata.create_all(engine)
    if EventRepository(session).get_active(DEMO_EVENT_ID) is not None:
        return
    session.add(
        Event(
            id=DEMO_EVENT_ID,
            org_id="org-demo",
            site_id="site-demo",
            created_by="cli",
            title="演示活动",
            access_level=ACCESS_LEVEL_PUBLIC,
            status=STATUS_ONGOING,
            notice="报名须知：活动开始前 10 分钟到场签到。",
            consent_text="报名资料将提供给活动主办方用于签到与统计",
            custom_questions=[],
        )
    )
    session.commit()


def main(argv: list[str] | None = None) -> int:
    """打印一份样例响应。"""
    args = build_parser().parse_args(argv)
    engine = build_engine(args.database_url or None)
    factory = build_session_factory(engine)
    session = factory()
    try:
        if args.seed_demo:
            seed_demo_event(session, engine)
        service = SignupFormService(
            event_repo=EventRepository(session),
            signup_repo=SignupRepository(session),
            profile_provider=CrmProfileStub(profiles=DEMO_PROFILE),
        )
        try:
            response = service.build_signup_form(args.event_id, args.member_id or None)
        except SignupError as exc:
            payload = {"code": exc.code, "message": exc.message}
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 1
        print(json.dumps(response.model_dump(), ensure_ascii=False, indent=2))
    finally:
        session.close()
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())