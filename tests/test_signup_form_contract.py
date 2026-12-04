"""接口契约用例：响应结构、自定义问题上限与题型约束。"""
from __future__ import annotations

from app.domain.signup.questions import MAX_CUSTOM_QUESTIONS


def test_response_top_level_keys(client, auth_headers) -> None:
    """响应体顶层字段固定为五个。"""
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)
    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {
        "prefill",
        "custom_questions",
        "notice",
        "need_review",
        "consent_text",
    }


def test_prefill_shape(client, auth_headers) -> None:
    """prefill 每项形如 {value, editable}。"""
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)
    prefill = response.json()["prefill"]
    assert set(prefill.keys()) == {"real_name", "company_name", "job_title", "industry"}
    for field in prefill.values():
        assert set(field.keys()) == {"value", "editable"}
        assert isinstance(field["value"], str)
        assert isinstance(field["editable"], bool)


def test_custom_questions_truncated_to_five(client, auth_headers) -> None:
    """活动配了 8 题 → 只返回前 5 题。"""
    response = client.get("/api/mini/events/event-questions-001/signup-form", headers=auth_headers)
    assert response.status_code == 200
    questions = response.json()["custom_questions"]
    assert len(questions) == MAX_CUSTOM_QUESTIONS
    assert [item["id"] for item in questions] == ["q1", "q2", "q3", "q4", "q5"]


def test_question_fields_and_types(client, auth_headers) -> None:
    """每题字段齐全；text 的 options 为空数组且 max_length 为正整数。"""
    response = client.get("/api/mini/events/event-closed-002/signup-form", headers={
        "X-Member-Id": "member-0001",
    })
    assert response.status_code == 200
    questions = response.json()["custom_questions"]
    assert len(questions) == 2
    text_question, single_question = questions
    for question in questions:
        assert set(question.keys()) == {
            "id", "type", "label", "required", "options", "max_length"
        }
    assert text_question["type"] == "text"
    assert text_question["options"] == []
    assert text_question["max_length"] > 0
    assert text_question["required"] is True
    assert single_question["type"] == "single"
    assert single_question["options"] == ["企业决策人", "业务负责人"]
    assert single_question["max_length"] == 0


def test_consent_text_present(client, auth_headers) -> None:
    """consent_text 文案到位。"""
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)
    assert response.json()["consent_text"] == "报名资料将提供给活动主办方用于签到与统计"


def test_notice_present(client, auth_headers) -> None:
    """notice 为报名须知文本。"""
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)
    assert "签到" in response.json()["notice"]
