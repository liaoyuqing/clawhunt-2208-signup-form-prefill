"""报名记录仓储。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.signup import EventSignup


class SignupRepository:
    """活动报名表的读写封装。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_active(self, event_id: str) -> list[EventSignup]:
        """列出活动的有效报名记录（排除已取消与软删除）。"""
        stmt = select(EventSignup).where(
            EventSignup.event_id == event_id,
            EventSignup.deleted_at.is_(None),
            EventSignup.status != "cancelled",
        )
        return list(self._session.execute(stmt).scalars().all())

    def has_active_signup(self, event_id: str, member_id: str) -> bool:
        """当前会员是否已经报名该活动。"""
        stmt = select(EventSignup.id).where(
            EventSignup.event_id == event_id,
            EventSignup.member_id == member_id,
            EventSignup.deleted_at.is_(None),
            EventSignup.status != "cancelled",
        )
        return self._session.execute(stmt).first() is not None

    def count_active(self, event_id: str) -> int:
        """活动有效报名人数。"""
        return len(self.list_active(event_id))
