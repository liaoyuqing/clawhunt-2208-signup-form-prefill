"""AC1：档案字段缺失时对应 prefill 为空字符串且 editable=true。

参数化覆盖 4 个字段各自缺失，以及整份档案缺失、字段为 None、字段为空串三种形态。
"""
from __future__ import annotations

import pytest

from tests.contact_guard import assert_no_contact

PREFILL_KEYS = ("real_name", "company_name", "job_title", "industry")


@pytest.mark.parametrize("missing_field", PREFILL_KEYS)
def test_missing_field_is_empty_string_and_editable(
    client, auth_headers, missing_field
) -> None:
    """单个字段缺失：该字段空串 + editable=true，其余三项保留档案值且同样可编辑。"""
    from app.clients.crm_profile import CrmProfileStub
    from tests.conftest import MEMBER_ID, PROFILES

    profile = dict(PROFILES[MEMBER_ID])
    profile.pop(missing_field)
    client.app.state.profile_provider = CrmProfileStub(profiles={MEMBER_ID: profile})

    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 200
    payload = response.json()
    field = payload["prefill"][missing_field]
    assert field["value"] == ""
    assert field["editable"] is True
    for other in PREFILL_KEYS:
        if other == missing_field:
            continue
        assert payload["prefill"][other]["value"] != ""
        assert payload["prefill"][other]["editable"] is True
    assert_no_contact(payload)


def test_all_fields_missing_yields_four_empty_editable_fields(client) -> None:
    """整份档案缺失：四个字段全为空串且 editable=true。"""
    from app.clients.crm_profile import CrmProfileStub

    client.app.state.profile_provider = CrmProfileStub(profiles={})

    response = client.get("/api/mini/events/event-public-001/signup-form")

    assert response.status_code == 200
    payload = response.json()
    assert set(payload["prefill"].keys()) == set(PREFILL_KEYS)
    for key in PREFILL_KEYS:
        assert payload["prefill"][key]["value"] == ""
        assert payload["prefill"][key]["editable"] is True
    assert_no_contact(payload)


@pytest.mark.parametrize("blank_value", [None, ""])
def test_blank_or_none_value_is_empty_string_and_editable(
    client, auth_headers, blank_value
) -> None:
    """档案字段为 None 或空串：同样落成空串 + editable=true。"""
    from app.clients.crm_profile import CrmProfileStub
    from tests.conftest import MEMBER_ID, PROFILES

    profile = dict(PROFILES[MEMBER_ID])
    profile["job_title"] = blank_value
    client.app.state.profile_provider = CrmProfileStub(profiles={MEMBER_ID: profile})

    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["prefill"]["job_title"]["value"] == ""
    assert payload["prefill"]["job_title"]["editable"] is True
    assert_no_contact(payload)


def test_complete_profile_is_filled_and_editable(client, auth_headers) -> None:
    """档案完整：四字段带出原值且 editable=true（允许本人修正过期信息）。"""
    response = client.get("/api/mini/events/event-public-001/signup-form", headers=auth_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["prefill"]["real_name"]["value"] == "测试会员甲"
    assert payload["prefill"]["real_name"]["editable"] is True
    assert payload["prefill"]["company_name"]["value"] == "虚构科技有限公司"
    assert payload["prefill"]["job_title"]["value"] == "产品经理"
    assert payload["prefill"]["industry"]["value"] == "智能制造"
    assert_no_contact(payload)
