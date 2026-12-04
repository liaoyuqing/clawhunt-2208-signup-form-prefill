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
# 前 3 位必须是 1[3-9]\d，之后允许数字之间夹空格、短横线或星号，总计 11 位左右。
MASKED_PHONE_RE = re.compile(r"1[3-9]\d(?:[\s\-*]{0,4}\d){4,11}")

# 标准 36 位 UUID（应用侧同样短路，这里独立重写一份，不复用应用代码）：
# 业务标识里的数字段不是联系方式，整串是标准 UUID 时不参与号码扫描。
UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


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
        assert PHONE_RE.search(text) is None, (
            f"响应含 11 位手机号格式字符串：{text!r}"
        )
        assert MASKED_PHONE_RE.search(text) is None, (
            f"响应含掩码手机号格式字符串：{text!r}"
        )
