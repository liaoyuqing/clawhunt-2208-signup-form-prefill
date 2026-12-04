"""报名表单预填接口的响应模型。

字段名严格用 snake_case。响应只允许出现这里声明的字段，
档案里的其它字段（含手机号、邮箱、微信号）一律不进入模型。
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

QuestionType = Literal["text", "single", "multi"]

PREFILL_FIELDS = ("real_name", "company_name", "job_title", "industry")


class PrefillField(BaseModel):
    """预填字段：值 + 是否可编辑。"""

    model_config = ConfigDict(extra="forbid")

    value: str = Field(default="", description="档案字段值；缺失为空字符串")
    editable: bool = Field(default=True, description="是否允许会员在报名页修改")


class CustomQuestion(BaseModel):
    """活动配置的自定义问题。"""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="问题标识")
    type: QuestionType = Field(default="text", description="题型：text / single / multi")
    label: str = Field(default="", description="题面")
    required: bool = Field(default=False, description="是否必答")
    options: list[str] = Field(default_factory=list, description="候选项；text 题型为空数组")
    max_length: int = Field(default=0, description="文本最大长度；text 题型为正整数")


class SignupFormResponse(BaseModel):
    """GET /api/mini/events/{id}/signup-form 的响应体。"""

    model_config = ConfigDict(extra="forbid")

    prefill: dict[str, PrefillField] = Field(description="四个预填字段")
    custom_questions: list[CustomQuestion] = Field(
        default_factory=list, description="自定义问题，最多 5 题"
    )
    notice: str = Field(default="", description="报名须知文本")
    need_review: bool = Field(default=False, description="是否需要主办方复核；闭门会为 true")
    consent_text: str = Field(default="", description="报名资料用途提示")


class ApiError(BaseModel):
    """错误响应体。"""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(description="错误码")
    message: str = Field(default="", description="错误说明")
