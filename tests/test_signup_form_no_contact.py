"""AC3：响应 JSON 递归检查不含 phone / email / wechat 键，也不含 11 位手机号格式字符串。

用 tests.contact_guard.assert_no_contact 对成功 / 409 / 403 三种响应都跑一遍。
"""
from __future__ import annotations

from app.domain.signup.sanitize import find_contact_violations
from tests.contact_guard import (
    FORBIDDEN_KEYS,
    PHONE_RE,
    assert_no_contact,
    collect_keys,
)


def test_success_response_has_no_contact(client, auth_headers) -> None:
    """成功响应（200）递归无联系方式。"""
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)
    assert response.status_code == 200
    payload = response.json()
    assert_no_contact(payload)
    for key in collect_keys(payload):
        for forbidden in FORBIDDEN_KEYS:
            assert forbidden not in key.lower()
    for text in [str(value) for value in payload.values() if isinstance(value, str)]:
        assert PHONE_RE.search(text) is None


def test_conflict_response_has_no_contact(client) -> None:
    """409 响应递归无联系方式。"""
    response = client.get(
        "/api/mini/events/event-closed-002/signup-form", headers={"X-Member-Id": "member-0003"}
    )
    assert response.status_code == 409
    payload = response.json()
    assert_no_contact(payload)


def test_forbidden_response_has_no_contact(client) -> None:
    """403 响应递归无联系方式。"""
    response = client.get("/api/mini/events/event-closed-001/signup-form")
    assert response.status_code == 403
    payload = response.json()
    assert_no_contact(payload)


def test_profile_contact_fields_never_reach_response(client, auth_headers) -> None:
    """档案桩里的手机号/邮箱/微信号绝不会出现在响应里。"""
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)
    body = response.text
    assert "13800138000" not in body
    assert "member.one@example.invalid" not in body
    assert "wx_test_member_one" not in body
    assert "13800138000" not in str(response.json())


def test_sanitize_detects_nested_and_masked_contacts() -> None:
    """反向对照：构造的泄漏载荷必须被守卫抓到（含嵌套与掩码形态）。"""
    leaking_payloads = [
        {"phone": "13800138000"},
        {"prefill": {"contact_phone": "13800138000"}},
        {"prefill": {"real_name": {"Phone": "13800138000"}}},
        {"prefill": {"real_name": {"EMAIL": "someone@example.invalid"}}},
        {"prefill": {"real_name": {"wechat_id": "wx_test_member"}}},
        {"notice": "请联系 13800138000"},
        {"notice": "请拨打 138****8000"},
        {"custom_questions": [{"label": "手机号", "value": "13800138000"}]},
    ]
    for payload in leaking_payloads:
        violations = find_contact_violations(payload)
        assert violations, f"守卫漏掉了载荷 {payload!r}"


def test_sanitize_allows_consent_text_mentioning_contact() -> None:
    """反例：文案里提到「联系方式」但没有号码，必须放行。"""
    payload = {
        "consent_text": "报名资料将提供给活动主办方用于签到与统计",
        "notice": "通知将通过你认证时绑定的联系方式发送",
    }
    assert find_contact_violations(payload) == []
