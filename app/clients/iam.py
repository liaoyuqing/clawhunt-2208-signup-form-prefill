"""S2-IAM 身份桩：判定当前请求是否已认证。

对接点：生产环境由 IAM 签发的会话令牌放在 Authorization 头，
本模块负责向 IAM 校验令牌并取出 member_id；令牌本身不落库、不回显。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthContext:
    """当前请求的身份上下文。"""

    member_id: str | None = None

    @property
    def is_authenticated(self) -> bool:
        """是否已认证。"""
        return bool(self.member_id)


class IamAuthenticator:
    """身份认证桩。

    stub 模式：读 Authorization 头或 X-Member-Id 头，头值即 member_id；
    http 模式：把令牌转发给 IAM 的令牌校验接口（对接点，见 README）。
    """

    def __init__(self, mode: str = "stub", base_url: str = "", token: str = "") -> None:
        self._mode = mode
        self._base_url = base_url
        self._token = token

    def authenticate(self, headers: dict[str, str]) -> AuthContext:
        """从请求头解析身份上下文。"""
        authorization = headers.get("authorization", "")
        raw = ""
        if authorization.lower().startswith("bearer "):
            raw = authorization.split(" ", 1)[1].strip()
        if not raw:
            raw = headers.get("x-member-id", "").strip()
        if not raw:
            return AuthContext(member_id=None)
        if self._mode == "http":
            return AuthContext(member_id=self._resolve_via_iam(raw))
        return AuthContext(member_id=raw)

    def _resolve_via_iam(self, session_token: str) -> str | None:
        """调用 IAM 令牌校验接口（对接点：GET {IAM_BASE_URL}/api/v1/sessions/verify）。"""
        if not self._base_url:
            return None
        import httpx

        headers = {"Accept": "application/json"}
        if self._token:
            headers["X-Client-Token"] = self._token
        response = httpx.get(
            f"{self._base_url}/api/v1/sessions/verify",
            params={"token": session_token},
            headers=headers,
            timeout=5.0,
        )
        if response.status_code != 200:
            return None
        payload = response.json()
        member_id = payload.get("member_id")
        return str(member_id) if member_id else None
