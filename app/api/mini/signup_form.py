"""小程序报名表单预填接口。

GET /api/mini/events/{id}/signup-form
成功返回 200 + SignupFormResponse；不可报名返回 409 + code；
未认证访问闭门会返回 403 + code=NEED_AUTH；活动不存在返回 404 + code=NOT_FOUND。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_member,
    get_db_session,
    get_profile_provider,
    get_settings,
    get_signup_form_service,
)
from app.clients.crm_profile import ProfileProvider
from app.clients.iam import AuthContext
from app.config import Settings
from app.schemas.signup_form import SignupFormResponse
from app.services.signup_form_service import SignupFormService

router = APIRouter(prefix="/api/mini/events", tags=["mini-signup-form"])


@router.get(
    "/{event_id}/signup-form",
    response_model=SignupFormResponse,
    summary="报名表单预填（含预填字段、自定义问题、须知与同意文案）",
)
def get_signup_form(
    event_id: str,
    session: Session = Depends(get_db_session),
    profile_provider: ProfileProvider = Depends(get_profile_provider),
    settings: Settings = Depends(get_settings),
    current_member: AuthContext = Depends(get_current_member),
    service: SignupFormService = Depends(get_signup_form_service),
) -> SignupFormResponse:
    """返回报名页所需的预填资料。响应不含任何联系方式。"""
    return service.build_signup_form(event_id, current_member.member_id)
