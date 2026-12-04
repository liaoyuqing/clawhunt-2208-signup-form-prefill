"""应用配置。

所有连接串、令牌与开关只从环境变量读取，代码里不写死任何密钥。
"""
from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return value.strip() if value else default


@dataclass(frozen=True)
class Settings:
    """运行期配置快照。"""

    database_url: str
    crm_profile_mode: str
    crm_profile_base_url: str
    crm_profile_token: str
    iam_mode: str
    iam_base_url: str
    iam_token: str
    default_notice: str
    default_consent_text: str


def load_settings() -> Settings:
    """从环境变量装配配置；未设置时使用本地可跑默认值。"""
    return Settings(
        database_url=_env("DATABASE_URL", "sqlite+pysqlite:///./signup_form.db"),
        crm_profile_mode=_env("CRM_PROFILE_MODE", "stub").lower(),
        crm_profile_base_url=_env("CRM_PROFILE_BASE_URL"),
        crm_profile_token=_env("CRM_PROFILE_TOKEN"),
        iam_mode=_env("IAM_MODE", "stub").lower(),
        iam_base_url=_env("IAM_BASE_URL"),
        iam_token=_env("IAM_TOKEN"),
        default_notice=_env(
            "DEFAULT_SIGNUP_NOTICE",
            "报名须知：请按活动安排到场，签到与统计仅使用报名时填写的信息。",
        ),
        default_consent_text=_env(
            "DEFAULT_CONSENT_TEXT",
            "报名资料将提供给活动主办方用于签到与统计",
        ),
    )
