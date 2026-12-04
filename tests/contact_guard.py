"""独立的联系方式断言（测试侧自实现，不复用应用代码）。"""
from __future__ import annotations

import re

FORBIDDEN_KEYS = ("phone", "email", "wechat")
PHONE_RE = re.compile(r"1[3-9]\d{9}")
# 掩码只认严格 11 位，138****12345（尾号 5 位）不算号码。
MASKED_PHONE_RE = re.compile(r"1[3-9]\d(?:\*{4}\d{4}|[\s\-]?\d{4}[\s\-]?\d{4})")
# 连续字母数字串：号码只在串内查，串含字母也照查（字母紧邻不等于安全）。
ALNUM_RUN_RE = re.compile(r"[0-9A-Za-z]+")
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
    """递归收集全部字符串值。"""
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


def has_phone_in_alnum_run(pattern: re.Pattern[str], text: str) -> bool:
    """任一连续字母数字串内含 11 位号码形态即命中；串里含字母不再放行。"""
    return any(pattern.search(run.group(0)) for run in ALNUM_RUN_RE.finditer(text))


def has_standalone(pattern: re.Pattern[str], text: str) -> bool:
    """掩码号是否独立成词：前后紧邻字符都不是字母或数字。"""
    for match in pattern.finditer(text):
        before = text[match.start() - 1:match.start()]
        after = text[match.end():match.end() + 1]
        if ALNUM_RE.fullmatch(before) is None and ALNUM_RE.fullmatch(after) is None:
            return True
    return False


def assert_no_contact(payload: object) -> None:
    """递归断言：无私密键名、无 11 位手机号子串、无掩码号码。"""
    for key in collect_keys(payload):
        lowered = key.lower()
        for forbidden in FORBIDDEN_KEYS:
            assert forbidden not in lowered, f"响应含禁用键名 {forbidden!r}（实际键名 {key!r}）"
    for text in collect_strings(payload):
        assert not has_phone_in_alnum_run(PHONE_RE, text), f"响应含 11 位手机号格式字符串：{text!r}"
        assert not has_standalone(MASKED_PHONE_RE, text), f"响应含掩码手机号格式字符串：{text!r}"
