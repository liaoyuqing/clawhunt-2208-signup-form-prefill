"""响应脱敏守卫（硬规）。

响应 JSON 里不得出现 phone / email / wechat 三类键名（任何层级、大小写不敏感），
也不得出现 11 位手机号（掩码形式同样拦截）。
本模块在响应发出前递归扫描整个响应体，命中即抛 ContactLeakError，
由全局异常处理转成 500，绝不把联系方式悄悄发出去。
"""
from __future__ import annotations

import re

from app.domain.signup.errors import ContactLeakError

# 键名黑名单：按子串匹配，contact_phone / email_address / wechat_id 同样拦下。
FORBIDDEN_KEY_TOKENS = ("phone", "email", "wechat")

# 11 位手机号连续子串。
PHONE_PATTERN = re.compile(r"1[3-9]\d{9}")
# 掩码形式：138****8000 / 138-1234-5678 / 138 1234 5678 等。
# 前 3 位必须是 1[3-9]\d，之后允许数字之间夹空格、短横线或星号，总计 11 位左右。
MASKED_PHONE_PATTERN = re.compile(r"1[3-9]\d(?:[\s\-*]{0,4}\d){4,11}")


def find_contact_violations(payload: object, path: str = "$") -> list[str]:
    """递归扫描 JSON 载荷，返回全部违规位置描述。"""
    violations: list[str] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            key_text = str(key)
            lowered = key_text.lower()
            if any(token in lowered for token in FORBIDDEN_KEY_TOKENS):
                violations.append(f"{path}.{key_text}: forbidden key")
            violations.extend(find_contact_violations(value, f"{path}.{key_text}"))
        return violations
    if isinstance(payload, (list, tuple)):
        for index, value in enumerate(payload):
            violations.extend(find_contact_violations(value, f"{path}[{index}]"))
        return violations
    if isinstance(payload, str):
        if PHONE_PATTERN.search(payload):
            violations.append(f"{path}: 11-digit phone number")
        elif MASKED_PHONE_PATTERN.search(payload):
            violations.append(f"{path}: masked phone number")
        return violations
    return violations


def assert_no_contact(payload: object) -> None:
    """命中联系方式即抛 ContactLeakError。"""
    violations = find_contact_violations(payload)
    if violations:
        raise ContactLeakError(message="响应包含联系方式，已拦截: " + "; ".join(violations))
