"""AC3：响应 JSON 递归检查不含 phone / email / wechat 键，也不含 11 位手机号格式字符串。

用 tests.contact_guard.assert_no_contact 对成功 / 409 / 403 三种响应都跑一遍。
"""
from __future__ import annotations

import pytest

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


def test_service_blocks_masked_phone_in_notice(client, auth_headers) -> None:
    """端到端反向对照：活动须知里混入掩码手机号时，服务端自检必须拦下并返回 500。"""
    from app.clients.crm_profile import CrmProfileStub
    from app.models.event import Event
    from tests.conftest import MEMBER_ID, PROFILES

    client.app.state.profile_provider = CrmProfileStub(profiles=PROFILES)
    session = client.app.dependency_overrides[
        __import__("app.api.deps", fromlist=["get_db_session"]).get_db_session
    ]()
    event = session.get(Event, "event-public-001")
    event.notice = "报名须知：请拨打 138****8000 确认到场"
    session.commit()

    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 500
    payload = response.json()
    assert payload["code"] == "CONTACT_LEAK"
    assert_no_contact(payload)


def test_independent_guard_catches_masked_phone() -> None:
    """测试侧独立守卫同样能识别掩码形态（证明规则本身有效，而非仅靠被测实现）。"""
    from tests.contact_guard import MASKED_PHONE_RE

    assert MASKED_PHONE_RE.search("138****8000") is not None
    assert MASKED_PHONE_RE.search("138-1234-5678") is not None
    assert MASKED_PHONE_RE.search("138 1234 5678") is not None
    assert MASKED_PHONE_RE.search("报名资料将提供给活动主办方用于签到与统计") is None

UUID_WITHOUT_PHONE = "12345678-1234-4abc-8def-1234567890ab"
UUID_WITH_PHONE = "12345678-1234-4abc-8def-139123456789"


def test_uuid_without_phone_digits_is_not_flagged() -> None:
    """UUID 各段都不含 11 位号码形态时放行（UUID 不再整串短路，仍逐段查号码）。"""
    payload = {"id": UUID_WITHOUT_PHONE, "label": "希望对接的资源类型"}
    assert find_contact_violations(payload) == []
    assert_no_contact(payload)


def test_uuid_with_phone_digits_is_flagged() -> None:
    """UUID 尾段内嵌 11 位号码形态时判违规：整串 UUID 不再特殊放行。"""
    assert find_contact_violations({"id": UUID_WITH_PHONE}) != []
    with pytest.raises(AssertionError):
        assert_no_contact({"id": UUID_WITH_PHONE})


def test_masked_phone_inside_uuid_like_string_still_flagged() -> None:
    """掩码号本身、自由文本里的号码串、内嵌号码的 UUID 都要拦。"""
    assert find_contact_violations({"id": "138****8000"}) != []
    assert find_contact_violations({"id": "138-1234-5678"}) != []
    assert find_contact_violations({"notice": "（138 1234 5678）"}) != []
    # 自由文本里嵌入 UUID 时仍按号码扫描（保守，宁可多报），不因整段含 UUID 就放过。
    assert find_contact_violations({"notice": f"活动标识 {UUID_WITH_PHONE} 电话 13812345678"}) != []


def test_uuid_shaped_question_id_returns_200(client, auth_headers) -> None:
    """端到端：自定义问题 id 用不含号码形态的 UUID 时，接口仍返回 200 且 prefill 正常。"""
    from app.api.deps import get_db_session
    from app.models.event import Event

    session = client.app.dependency_overrides[get_db_session]()
    event = session.get(Event, "event-public-001")
    event.custom_questions = [
        {
            "id": UUID_WITHOUT_PHONE,
            "type": "text",
            "label": "希望对接的资源类型",
            "required": True,
            "max_length": 120,
        }
    ]
    session.commit()

    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["custom_questions"][0]["id"] == UUID_WITHOUT_PHONE
    assert payload["prefill"]["real_name"]["value"]
    assert_no_contact(payload)


HEX_ID_WITHOUT_PHONE = "a1b2c3d4e5f60718293a4b5c6d7e8f90"
HEX_ID_WITH_PHONE = "a1b2c3d413912345678e5f6a7b8c9d0e"


def test_hex_id_without_phone_not_flagged(client, auth_headers) -> None:
    """32 位十六进制 id 不含号码形态时放行：返回 200，不误判成 CONTACT_LEAK。"""
    from app.api.deps import get_db_session
    from app.models.event import Event

    assert find_contact_violations({"id": HEX_ID_WITHOUT_PHONE}) == []
    assert_no_contact({"id": HEX_ID_WITHOUT_PHONE})

    session = client.app.dependency_overrides[get_db_session]()
    event = session.get(Event, "event-public-001")
    event.custom_questions = [
        {
            "id": HEX_ID_WITHOUT_PHONE,
            "type": "text",
            "label": "希望对接的资源类型",
            "required": False,
            "max_length": 120,
        }
    ]
    session.commit()

    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["custom_questions"][0]["id"] == HEX_ID_WITHOUT_PHONE
    assert "CONTACT_LEAK" not in response.text
    assert_no_contact(payload)


def test_hex_id_embedding_phone_is_flagged() -> None:
    """32 位十六进制 id 内嵌 11 位号码形态时判违规（串含字母也照查）。"""
    assert find_contact_violations({"id": HEX_ID_WITH_PHONE}) != []
    with pytest.raises(AssertionError):
        assert_no_contact({"id": HEX_ID_WITH_PHONE})


def test_phone_adjacent_to_letters_is_flagged() -> None:
    """号码紧邻字母仍判违规：串内出现 11 位号码形态即拦，不因含字母放行。"""
    assert find_contact_violations({"id": "order-A13812345678-X"}) != []
    assert find_contact_violations({"id": "sku13812345678"}) != []
    assert find_contact_violations({"id": "abc13812345678"}) != []
    with pytest.raises(AssertionError):
        assert_no_contact({"id": "abc13812345678"})


def test_digit_run_with_phone_substring_is_flagged() -> None:
    """纯数字串里的 11 位号码必须拦：138123456789（12 位）不允许靠子串漏网。"""
    assert find_contact_violations({"notice": "联系电话 138123456789"}) != []
    assert find_contact_violations({"notice": "1381234567890"}) != []
    assert find_contact_violations({"id": "138123456789"}) != []

    with pytest.raises(AssertionError):
        assert_no_contact({"notice": "138123456789"})


def test_phone_with_punctuation_still_flagged() -> None:
    """标点包裹的真号码仍要拦下：边界规则只放过标识符内的数字段。"""
    assert find_contact_violations({"notice": "联系电话：13812345678。"}) != []
    assert find_contact_violations({"notice": "（138-1234-5678）"}) != []
    assert find_contact_violations({"notice": "到场请联系 13800138000，"}) != []


def _set_notice(client, text: str) -> None:
    """把公开活动的须知改成给定文案，用于端到端验证守卫放行/拦截。"""
    from app.api.deps import get_db_session
    from app.models.event import Event

    session = client.app.dependency_overrides[get_db_session]()
    event = session.get(Event, "event-public-001")
    event.notice = text
    session.commit()


def test_masked_phone_with_trailing_extra_digit_is_not_flagged(client, auth_headers) -> None:
    """掩码 4 位 + 尾号 5 位（合计 12 位）不是 11 位号码：不得误判成 CONTACT_LEAK。"""
    assert find_contact_violations({"notice": "报名须知：138****12345"}) == []

    _set_notice(client, "报名须知：138****12345")
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 200
    assert "CONTACT_LEAK" not in response.text
    assert_no_contact(response.json())


def test_masked_phone_truncated_below_seven_digits_is_not_flagged(client, auth_headers) -> None:
    """掩码 4 位 + 尾号 3 位（可见数字不足 7 位）不构成号码形态，同样放行。"""
    assert find_contact_violations({"notice": "报名须知：138****800"}) == []

    _set_notice(client, "报名须知：138****800")
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 200
    assert "CONTACT_LEAK" not in response.text
    assert_no_contact(response.json())


def test_ten_digit_run_not_flagged() -> None:
    """纯数字 10 位（1381234567）与不含号码形态的订单号（A2026120412）必须放行。"""
    assert find_contact_violations({"id": "1381234567"}) == []
    assert find_contact_violations({"notice": "订单尾号 1381234567"}) == []
    assert find_contact_violations({"id": "A2026120412"}) == []
    assert_no_contact({"id": "1381234567"})
    assert_no_contact({"id": "A2026120412"})
