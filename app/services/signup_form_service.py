"""报名表单预填服务。

编排顺序：取活动（不存在 → 404 NOT_FOUND）→ 取当前身份（未认证访问闭门会 → 403）
→ 报名资格判定（409 + code）→ 从会员档案取白名单四字段组装 prefill
→ 装配自定义问题（最多 5 题）、须知、need_review、consent_text
→ 出参前过脱敏守卫 assert_no_contact。
"""
from __future__ import annotations

from app.clients.crm_profile import PREFILL_WHITELIST, ProfileProvider
from app.domain.signup.errors import EventNotFound
from app.domain.signup.policy import evaluate_signup_state
from app.domain.signup.questions import load_questions
from app.domain.signup.sanitize import assert_no_contact
from app.repositories.event_repo import EventRepository
from app.repositories.signup_repo import SignupRepository
from app.schemas.signup_form import PrefillField, SignupFormResponse


class SignupFormService:
    """报名表单预填的用例编排。"""

    def __init__(
        self,
        event_repo: EventRepository,
        signup_repo: SignupRepository,
        profile_provider: ProfileProvider,
        default_notice: str = "",
        default_consent_text: str = "",
    ) -> None:
        self._event_repo = event_repo
        self._signup_repo = signup_repo
        self._profile_provider = profile_provider
        self._default_notice = default_notice
        self._default_consent_text = default_consent_text

    def build_signup_form(self, event_id: str, member_id: str | None) -> SignupFormResponse:
        """装配报名表单；活动不存在抛 EventNotFound，其余异常由调用方转 HTTP。"""
        event = self._event_repo.get_active(event_id)
        if event is None:
            raise EventNotFound()

        signed_count = self._signup_repo.count_active(event.id)
        has_signed = False
        if member_id:
            has_signed = self._signup_repo.has_active_signup(event.id, member_id)

        evaluate_signup_state(event, member_id, has_signed, signed_count)

        profile = self._profile_provider.fetch_profile(member_id) if member_id else None
        prefill = self._build_prefill(profile)

        response = SignupFormResponse(
            prefill=prefill,
            custom_questions=load_questions(event.custom_questions),
            notice=event.notice or self._default_notice,
            need_review=event.is_closed_door,
            consent_text=event.consent_text or self._default_consent_text,
        )
        assert_no_contact(response.model_dump())
        return response

    def _build_prefill(self, profile) -> dict[str, PrefillField]:
        """按白名单组装四个预填字段。

        档案缺失或字段为空 → value 为空字符串且 editable=True；
        档案有值 → value 为原值且 editable=False（已是准确资料，默认只读）。
        """
        prefill: dict[str, PrefillField] = {}
        for field_name in PREFILL_WHITELIST:
            value = profile.get(field_name) if profile is not None else ""
            if value:
                prefill[field_name] = PrefillField(value=value, editable=False)
            else:
                prefill[field_name] = PrefillField(value="", editable=True)
        return prefill
