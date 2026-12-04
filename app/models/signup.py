"""活动报名表。"""
from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, RecordMixin, table_args

SIGNUP_STATUS_SIGNED = "signed"
SIGNUP_STATUS_PENDING = "pending"
SIGNUP_STATUS_CANCELLED = "cancelled"


class EventSignup(Base, RecordMixin):
    """会员对活动的报名记录。"""

    __tablename__ = "event_signups"
    __table_args__ = table_args()

    event_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    member_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SIGNUP_STATUS_SIGNED
    )
