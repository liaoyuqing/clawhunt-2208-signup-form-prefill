"""AC2：不可报名返回 409 + code；未认证访问闭门会返回 403 + code=NEED_AUTH。"""
from __future__ import annotations

import json

import pytest

from tests.contact_guard import assert_no_contact


@pytest.mark.parametrize(
    ("event_id", "member_id", "expected_code"),
    [
        ("event-closed-002", "member-0003", "ALREADY_SIGNED"),
        ("event-closed-004", "member-0001", "SIGNUP_CLOSED"),
        ("event-ended-001", "member-0001", "EVENT_ENDED"),
        ("event-closed-003", "member-0001", "FULL"),
    ],
)
def test_blocked_returns_409_with_code(
    client, event_id, member_id, expected_code
) -> None:
    """四种不可报名情形：409 + 对应 code。"""
    response = client.get(
        f"/api/mini/events/{event_id}/signup-form", headers={"X-Member-Id": member_id}
    )
    assert response.status_code == 409
    payload = response.json()
    assert payload["code"] == expected_code
    assert "message" in payload
    assert_no_contact(payload)


def test_already_signed_returns_409_already_signed(client) -> None:
    """AC2 主用例：已报名用户 → 409 + code=ALREADY_SIGNED。"""
    response = client.get(
        "/api/mini/events/event-closed-002/signup-form",
        headers={"X-Member-Id": "member-0003"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "ALREADY_SIGNED"


def test_unauthenticated_closed_door_returns_403_need_auth(client) -> None:
    """AC2 主用例：未认证访问闭门会 → 403 + code=NEED_AUTH。"""
    response = client.get("/api/mini/events/event-closed-001/signup-form")
    assert response.status_code == 403
    assert response.json()["code"] == "NEED_AUTH"


def test_unauthenticated_public_event_returns_200(client) -> None:
    """对照：未认证访问公开活动 → 200。"""
    response = client.get("/api/mini/events/event-public-001/signup-form")
    assert response.status_code == 200
    assert response.json()["prefill"]["real_name"]["value"] == ""


def test_closed_door_sets_need_review_true(client) -> None:
    """闭门会 need_review=true。"""
    response = client.get(
        "/api/mini/events/event-closed-001/signup-form", headers={"X-Member-Id": "member-0001"}
    )
    assert response.status_code == 200
    assert response.json()["need_review"] is True


def test_public_event_sets_need_review_false(client) -> None:
    """公开活动 need_review=false。"""
    response = client.get("/api/mini/events/event-public-001/signup-form")
    assert response.status_code == 200
    assert response.json()["need_review"] is False


def test_unknown_event_returns_404_not_found(client) -> None:
    """活动不存在 → 404 + code=NOT_FOUND。"""
    response = client.get("/api/mini/events/event-does-not-exist/signup-form")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


def test_need_auth_precedes_already_signed(client) -> None:
    """未认证用户访问「已有他人报名」的闭门会 → 403 而非 409（不泄露报名情况）。"""
    response = client.get("/api/mini/events/event-closed-002/signup-form")
    assert response.status_code == 403
    assert response.json()["code"] == "NEED_AUTH"


@pytest.mark.parametrize(
    ("event_id", "headers", "expected_status", "expected_code"),
    [
        ("event-closed-001", {}, 403, "NEED_AUTH"),
        ("event-does-not-exist", {}, 404, "NOT_FOUND"),
        ("event-closed-002", {"X-Member-Id": "member-0003"}, 409, "ALREADY_SIGNED"),
    ],
)
def test_error_body_contains_only_code_and_message(
    client, event_id, headers, expected_status, expected_code
) -> None:
    """403 / 404 / 409 错误体键集恰为 {code, message}，不回显请求里的 event_id。"""
    response = client.get(f"/api/mini/events/{event_id}/signup-form", headers=headers)
    assert response.status_code == expected_status
    payload = response.json()
    assert sorted(payload.keys()) == ["code", "message"]
    assert payload["code"] == expected_code
    serialized = json.dumps(payload, ensure_ascii=False)
    assert event_id not in serialized
    assert event_id not in response.text
