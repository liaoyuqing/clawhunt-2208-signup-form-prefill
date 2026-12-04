"""报名资格判定。

判定顺序固定为：先判身份（未认证访问闭门会 → NEED_AUTH / 403），
再判报名记录（已报名 → ALREADY_SIGNED / 409），最后判活动状态与名额。
身份判定在前是为了避免把「这场闭门会有人报名」泄露给未认证访客。
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.domain.signup.errors import NeedAuth, SignupBlocked
from app.models.event import Event

CODE_ALREADY_SIGNED = "ALREADY_SIGNED"
CODE_SIGNUP_CLOSED = "SIGNUP_CLOSED"
CODE_EVENT_ENDED = "EVENT_ENDED"
CODE_FULL = "FULL"
CODE_NEED_AUTH = "NEED_AUTH"


def _now() -> datetime:
    """当前 UTC 时间。"""
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | None) -> datetime | None:
    """把 naive 时间当作 UTC 处理。"""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def ensure_authenticated(event: Event, member_id: str | None) -> None:
    """未认证用户访问非公开活动 → 403 NEED_AUTH。"""
    if event.is_closed_door and not member_id:
        raise NeedAuth()


def ensure_not_signed(event: Event, member_id: str | None, has_signed: bool) -> None:
    """已报名 → 409 ALREADY_SIGNED。"""
    if member_id and has_signed:
        raise SignupBlocked(message="你已报名该活动", code=CODE_ALREADY_SIGNED)


def ensure_signup_open(event: Event, now: datetime | None = None) -> None:
    """报名已截止 → 409 SIGNUP_CLOSED。"""
    current = now or _now()
    close_at = _as_utc(event.signup_close_at)
    if close_at is not None and current >= close_at:
        raise SignupBlocked(message="该活动报名已截止", code=CODE_SIGNUP_CLOSED)


def ensure_event_not_ended(event: Event, now: datetime | None = None) -> None:
    """活动已结束 → 409 EVENT_ENDED。"""
    current = now or _now()
    if event.status == "ended":
        raise SignupBlocked(message="该活动已结束", code=CODE_EVENT_ENDED)
    end_at = _as_utc(event.event_end_at)
    if end_at is not None and current >= end_at:
        raise SignupBlocked(message="该活动已结束", code=CODE_EVENT_ENDED)


def ensure_not_full(event: Event, signed_count: int, now: datetime | None = None) -> None:
    """满员且不开放候补 → 409 FULL。capacity 为 0 表示不限人数。"""
    if event.capacity and event.capacity > 0 and signed_count >= event.capacity:
        if not event.allow_waitlist:
            raise SignupBlocked(message="该活动已满员", code=CODE_FULL)


def evaluate_signup_state(
    event: Event,
    member_id: str | None,
    has_signed: bool,
    signed_count: int,
    now: datetime | None = None,
) -> None:
    """按固定顺序做报名资格判定，任一不满足即抛 SignupBlocked / NeedAuth。"""
    ensure_authenticated(event, member_id)
    ensure_not_signed(event, member_id, has_signed)
    ensure_signup_open(event, now)
    ensure_event_not_ended(event, now)
    ensure_not_full(event, signed_count, now)
