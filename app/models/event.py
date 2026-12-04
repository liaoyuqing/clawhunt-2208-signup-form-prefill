"""活动表。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, RecordMixin, table_args

ACCESS_LEVEL_PUBLIC = "public"
ACCESS_LEVEL_CLOSED_DOOR = "closed_door"

STATUS_ONGOING = "ongoing"
STATUS_ENDED = "ended"


class Event(Base, RecordMixin):
    """小程序可报名的活动。"""

    __tablename__ = "events"
    __table_args__ = table_args()

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    access_level: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ACCESS_LEVEL_PUBLIC
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=STATUS_ONGOING)
    signup_open_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    signup_close_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    event_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    event_end_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    allow_waitlist: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notice: Mapped[str] = mapped_column(Text, nullable=False, default="")
    consent_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    custom_questions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    @property
    def is_closed_door(self) -> bool:
        """闭门会：未认证用户不得访问。"""
        return self.access_level == ACCESS_LEVEL_CLOSED_DOOR

    @property
    def is_public(self) -> bool:
        """公开活动。"""
        return self.access_level == ACCESS_LEVEL_PUBLIC
