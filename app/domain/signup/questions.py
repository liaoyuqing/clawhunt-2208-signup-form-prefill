"""自定义问题装配。

来源：活动配置表 events.custom_questions（JSON 数组）。
规则：按配置顺序取前 5 题；超出部分截断并记录一条日志。
题型仅允许 text / single / multi：text 的 options 为空数组、max_length 为正整数；
single / multi 的 options 为候选项数组、max_length 记 0（不适用）。
"""
from __future__ import annotations

import logging

from app.schemas.signup_form import CustomQuestion

logger = logging.getLogger(__name__)

MAX_CUSTOM_QUESTIONS = 5
QUESTION_TYPES = ("text", "single", "multi")
DEFAULT_TEXT_MAX_LENGTH = 200


def load_questions(raw_questions: list | None) -> list[CustomQuestion]:
    """把活动配置的自定义问题装配成响应模型，最多 5 题。"""
    items = list(raw_questions or [])
    if len(items) > MAX_CUSTOM_QUESTIONS:
        logger.warning(
            "question_truncated configured=%d kept=%d", len(items), MAX_CUSTOM_QUESTIONS
        )
        items = items[:MAX_CUSTOM_QUESTIONS]

    questions: list[CustomQuestion] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        question_type = str(item.get("type") or "text").strip().lower()
        if question_type not in QUESTION_TYPES:
            question_type = "text"
        raw_options = item.get("options") or []
        options = [str(option) for option in raw_options] if question_type != "text" else []
        if question_type == "text":
            raw_max_length = item.get("max_length") or DEFAULT_TEXT_MAX_LENGTH
            try:
                max_length = int(raw_max_length)
            except (TypeError, ValueError):
                max_length = DEFAULT_TEXT_MAX_LENGTH
            if max_length <= 0:
                max_length = DEFAULT_TEXT_MAX_LENGTH
        else:
            max_length = 0
        questions.append(
            CustomQuestion(
                id=str(item.get("id") or f"q{index + 1}"),
                type=question_type,
                label=str(item.get("label") or ""),
                required=bool(item.get("required", False)),
                options=options,
                max_length=max_length,
            )
        )
    return questions
