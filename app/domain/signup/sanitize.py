"""响应脱敏守卫（硬规）：响应 JSON 不得出现 phone / email / wechat 键名，也不得出现 11 位手机号（含掩码）。

命中即抛 ContactLeakError，由全局异常处理转成 500，绝不把联系方式悄悄发出去。
"""
from __future__ import annotations

import re

from app.domain.signup.errors import ContactLeakError

FORBIDDEN_KEY_TOKENS = ("phone", "email", "wechat")

# 11 位手机号形态；掩码只认严格 11 位，故 138****12345（尾号 5 位）不算号码。
PHONE_PATTERN = re.compile(r"1[3-9]\d{9}")
MASKED_PHONE_PATTERN = re.compile(r"1[3-9]\d(?:\*{4}\d{4}|[\s\-]?\d{4}[\s\-]?\d{4})")
# 标准 36 位 UUID 整串短路：业务主键里的数字段可能凑出 11 位号码，不能误判。
UUID_PATTERN = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
ALNUM_PATTERN = re.compile(r"[0-9A-Za-z]")


def _is_alnum(char: str) -> bool:
    """单个字符是否为字母或数字；越界传空串返回 False。"""
    return bool(char) and ALNUM_PATTERN.fullmatch(char) is not None


def _token_has_letter(text: str, start: int, end: int) -> bool:
    """号码所在的连续字母数字串是否含字母（含字母即标识符，如订单号、十六进制 id）。"""
    while start > 0 and _is_alnum(text[start - 1]):
        start -= 1
    while end < len(text) and _is_alnum(text[end]):
        end += 1
    return any(char.isalpha() for char in text[start:end])


def _bounded(pattern: re.Pattern[str], text: str) -> bool:
    """掩码号是否独立成词：match 前后紧邻字符都不是字母或数字。"""
    for match in pattern.finditer(text):
        before = text[match.start() - 1:match.start()]
        after = text[match.end():match.end() + 1]
        if not _is_alnum(before) and not _is_alnum(after):
            return True
    return False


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
        if UUID_PATTERN.fullmatch(payload.strip()):
            return violations
        # 从严口径：号码只要落在纯数字串里就判违规。138123456789（12 位）含合法 11 位子串，
        # 按「响应不得含 11 位手机号格式字符串」一律拦下——宁误拦不漏放，因为漏放会真泄漏。
        # 掩码形态（138****12345）与含字母标识符（订单号、32 位十六进制 id）仍放行。
        if any(not _token_has_letter(payload, m.start(), m.end()) for m in PHONE_PATTERN.finditer(payload)):
            violations.append(f"{path}: 11-digit phone number")
        elif _bounded(MASKED_PHONE_PATTERN, payload):
            violations.append(f"{path}: masked phone number")
        return violations
    return violations


def assert_no_contact(payload: object) -> None:
    """命中联系方式即抛 ContactLeakError。"""
    violations = find_contact_violations(payload)
    if violations:
        raise ContactLeakError(message="响应包含联系方式，已拦截: " + "; ".join(violations))
