"""S2-CRM 会员档案接口桩。

对接点：会员档案来自会员数据中台，接口形态为
GET {CRM_PROFILE_BASE_URL}/api/v1/member-profiles/{member_id}，
返回会员整条档案；本模块只取白名单四字段，联系方式一律不进业务层。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

# 白名单：只有这四个字段允许进入报名表单预填。
PREFILL_WHITELIST: tuple[str, ...] = (
    "real_name",
    "company_name",
    "job_title",
    "industry",
)


@dataclass(frozen=True)
class MemberProfile:
    """会员档案（只保留白名单字段）。"""

    real_name: str = ""
    company_name: str = ""
    job_title: str = ""
    industry: str = ""

    def get(self, field_name: str) -> str:
        """按字段名取值，缺失或 None 一律返回空字符串。"""
        if field_name not in PREFILL_WHITELIST:
            return ""
        value = getattr(self, field_name, "")
        return value if isinstance(value, str) else ""


class ProfileProvider(Protocol):
    """档案来源协议：桩与真实 HTTP 客户端同形。"""

    def fetch_profile(self, member_id: str) -> MemberProfile:
        """取会员档案；档案不存在或缺字段时返回带空串的 MemberProfile。"""


@dataclass
class CrmProfileStub:
    """会员档案接口桩。"""

    profiles: dict[str, dict[str, str]] = field(default_factory=dict)

    def fetch_profile(self, member_id: str) -> MemberProfile:
        """从桩数据里取档案，只透出白名单四字段。"""
        raw = self.profiles.get(member_id, {})
        return MemberProfile(
            real_name=raw.get("real_name", "") or "",
            company_name=raw.get("company_name", "") or "",
            job_title=raw.get("job_title", "") or "",
            industry=raw.get("industry", "") or "",
        )


@dataclass
class HttpCrmProfileClient:
    """会员档案真实客户端（对接点，见 README）。"""

    base_url: str
    token: str = ""
    timeout: float = 5.0

    def fetch_profile(self, member_id: str) -> MemberProfile:
        """调用会员数据中台档案接口并裁剪为白名单四字段。"""
        import httpx

        headers = {"Accept": "application/json"}
        if self.token:
            headers["X-Client-Token"] = self.token
        response = httpx.get(
            f"{self.base_url}/api/v1/member-profiles/{member_id}",
            headers=headers,
            timeout=self.timeout,
        )
        if response.status_code != 200:
            return MemberProfile()
        payload = response.json()
        if not isinstance(payload, dict):
            return MemberProfile()
        return MemberProfile(
            real_name=str(payload.get("real_name") or ""),
            company_name=str(payload.get("company_name") or ""),
            job_title=str(payload.get("job_title") or ""),
            industry=str(payload.get("industry") or ""),
        )


def build_profile_provider(
    mode: str, base_url: str = "", token: str = "", stub: CrmProfileStub | None = None
) -> ProfileProvider:
    """按配置挑选档案来源：stub 用接口桩，http 用真实客户端。"""
    if mode == "http" and base_url:
        return HttpCrmProfileClient(base_url=base_url, token=token)
    return stub or CrmProfileStub()
