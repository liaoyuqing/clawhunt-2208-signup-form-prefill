"""FastAPI 依赖装配。"""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.clients.crm_profile import ProfileProvider
from app.clients.iam import AuthContext, IamAuthenticator
from app.config import Settings, load_settings
from app.db.session import build_engine, build_session_factory
from app.repositories.event_repo import EventRepository
from app.repositories.signup_repo import SignupRepository
from app.services.signup_form_service import SignupFormService


def get_settings() -> Settings:
    """取运行期配置。"""
    return load_settings()


def get_db_session() -> Iterator[Session]:
    """每请求一个数据库会话（连接串来自环境变量）。"""
    settings = load_settings()
    engine = build_engine(settings.database_url)
    factory = build_session_factory(engine)
    session = factory()
    try:
        yield session
    finally:
        session.close()


def get_authenticator(request: Request) -> IamAuthenticator:
    """取身份认证器（S2-IAM 对接点）。"""
    return request.app.state.authenticator


def get_current_member(
    request: Request,
    authenticator: IamAuthenticator = Depends(get_authenticator),
    authorization: str | None = Header(default=None),
    x_member_id: str | None = Header(default=None),
) -> AuthContext:
    """解析当前身份；未认证时 member_id 为 None。"""
    headers = dict(request.headers)
    if authorization:
        headers["authorization"] = authorization
    if x_member_id:
        headers["x-member-id"] = x_member_id
    return authenticator.authenticate(headers)


def get_profile_provider(request: Request) -> ProfileProvider:
    """取会员档案来源（接口桩或真实客户端）。"""
    return request.app.state.profile_provider


def get_signup_form_service(
    session: Session = Depends(get_db_session),
    profile_provider: ProfileProvider = Depends(get_profile_provider),
    settings: Settings = Depends(get_settings),
) -> SignupFormService:
    """装配报名表单服务。"""
    return SignupFormService(
        event_repo=EventRepository(session),
        signup_repo=SignupRepository(session),
        profile_provider=profile_provider,
        default_notice=settings.default_notice,
        default_consent_text=settings.default_consent_text,
    )
