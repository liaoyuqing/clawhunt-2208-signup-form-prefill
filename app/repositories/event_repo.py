"""活动仓储。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.event import Event


class EventRepository:
    """活动表的读写封装。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_active(self, event_id: str) -> Event | None:
        """按主键取活动；软删除的记录视为不存在。"""
        stmt = select(Event).where(Event.id == event_id, Event.deleted_at.is_(None))
        return self._session.execute(stmt).scalar_one_or_none()
