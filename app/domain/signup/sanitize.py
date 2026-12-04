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
# 只认严格的 11 位形态：138****1234（4 位星号掩码 + 4 位尾号）或 138-1234-5678 / 138 1234 5678（分隔符）。\n# 掩码按 4 位数字计、尾号必须正好 4 位，故 138****12345 与 138****800 都不算号码。
MASKED_PHONE_PATTERN = re.compile(r"1[3-9]\d(?:\*{4}\d{4}|[\s\-]?\d{4}[\s\-]?\d{4})")

# 标准 36 位 UUID：活动 id、自定义问题 id 等业务标识用这个形态。
# 业务表统一用 UUID 主键，其数字段可能凑出 1[3-9] 开头的 11 位数字，
# 若不短路会被号码正则误判成手机号，故整串是标准 UUID 时跳过号码扫描。
UUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)

# 字母数字字符：号码两侧紧邻它，说明该数字段是标识符的一部分（订单号、十六进制 id）。
WORD_CHAR_PATTERN = re.compile(r"[0-9A-Za-z]")


def _is_word_char(char: str) -> bool:
    """单个字符是否为字母或数字；越界传空串返回 False。"""
    return bool(char) and WORD_CHAR_PATTERN.fullmatch(char) is not None


def _bounded(pattern: re.Pattern[str], text: str) -> re.Match[str] | None:
    """号码只在独立成词时算命中：match 前后紧邻字符都不是字母或数字。

    这样 32 位十六进制 id、订单号 A13812345678X 里的数字段不会被当成手机号；
    而「联系电话：13812345678。」这类标点包裹的真号码仍然命中。
    """
    for match in pattern.finditer(text):
        before = text[match.start() - 1:match.start()]
        after = text[match.end():match.end() + 1]
        if not _is_word_char(before) and not _is_word_char(after):
            return match
    return None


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
        # 整串是标准 UUID 时只看键名、不扫号码：UUID 里的数字不是联系方式。
        # 注意这里是整串匹配，不做前缀或子串短路，UUID 片段仍会被正常扫描。
        if UUID_PATTERN.fullmatch(payload.strip()):
            return violations
        if _bounded(PHONE_PATTERN, payload):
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
