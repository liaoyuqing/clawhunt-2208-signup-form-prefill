"""独立的联系方式递归断言（测试侧自实现，不复用应用代码）。

验收 AC3：响应 JSON 递归检查不含 phone / email / wechat 键，
也不含 11 位手机号格式的字符串（含掩码形式）。
本模块刻意独立于 app.domain.signup.sanitize，避免「用被测代码验被测代码」。
"""
from __future__ import annotations

import re

FORBIDDEN_KEYS = ("phone", "email", "wechat")
PHONE_RE = re.compile(r"1[3-9]\d{9}")
# 掩码形态：138****8000 / 138-1234-5678 / 138 1234 5678 等。
# 只认严格的 11 位形态：138****1234（4 位星号掩码 + 4 位尾号）或 138-1234-5678 / 138 1234 5678（分隔符）。\n# 掩码按 4 位数字计、尾号必须正好 4 位，故 138****12345 与 138****800 都不算号码。
MASKED_PHONE_RE = re.compile(r"1[3-9]\d(?:\*{4}\d{4}|[\s\-]?\d{4}[\s\-]?\d{4})")

# 标准 36 位 UUID（应用侧同样短路，这里独立重写一份，不复用应用代码）：
# 业务标识里的数字段不是联系方式，整串是标准 UUID 时不参与号码扫描。
UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)

# 字母数字字符：号码紧邻它说明是标识符的一部分（十六进制 id、订单号），不算联系方式。
ALNUM_RE = re.compile(r"[0-9A-Za-z]")


def collect_keys(payload: object, found: list[str] | None = None) -> list[str]:
    """递归收集全部键名（含嵌套 dict 与 list 内的对象）。"""
    if found is None:
        found = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            found.append(str(key))
            collect_keys(value, found)
    elif isinstance(payload, (list, tuple)):
        for item in payload:
            collect_keys(item, found)
    return found


def collect_strings(payload: object, found: list[str] | None = None) -> list[str]:
    """递归收集全部字符串值（含嵌套 dict 与 list 内的字符串）。"""
    if found is None:
        found = []
    if isinstance(payload, dict):
        for value in payload.values():
            collect_strings(value, found)
    elif isinstance(payload, (list, tuple)):
        for item in payload:
            collect_strings(item, found)
    elif isinstance(payload, str):
        found.append(payload)
    return found


def has_standalone(pattern: re.Pattern[str], text: str) -> bool:
    """号码是否独立成词：match 前后紧邻字符都不是字母或数字。"""
    for match in pattern.finditer(text):
        before = text[match.start() - 1:match.start()]
        after = text[match.end():match.end() + 1]
        before_alnum = ALNUM_RE.fullmatch(before) is not None
        after_alnum = ALNUM_RE.fullmatch(after) is not None
        if not before_alnum and not after_alnum:
            return True
    return False


def assert_no_contact(payload: object) -> None:
    """递归断言：无私密键名、无 11 位手机号子串、无掩码号码。"""
    for key in collect_keys(payload):
        lowered = key.lower()
        for forbidden in FORBIDDEN_KEYS:
            assert forbidden not in lowered, (
                f"响应含禁用键名 {forbidden!r}（实际键名 {key!r}）"
            )
    for text in collect_strings(payload):
        if UUID_RE.fullmatch(text.strip()):
            continue
        assert not has_standalone(PHONE_RE, text), (
            f"响应含 11 位手机号格式字符串：{text!r}"
        )
        assert not has_standalone(MASKED_PHONE_RE, text), (
            f"响应含掩码手机号格式字符串：{text!r}"
        )
