"""报名域错误。"""
from __future__ import annotations


class SignupError(Exception):
    """报名域基础异常。"""

    code = "SIGNUP_ERROR"
    http_status = 500
    message = "报名请求无法处理"

    def __init__(self, message: str | None = None, code: str | None = None) -> None:
        self.message = message or type(self).message
        if code:
            self.code = code
        super().__init__(self.message)


class EventNotFound(SignupError):
    """活动不存在。"""

    code = "NOT_FOUND"
    http_status = 404
    message = "活动不存在"


class SignupBlocked(SignupError):
    """当前用户不可报名（HTTP 409）。"""

    code = "SIGNUP_BLOCKED"
    http_status = 409
    message = "当前不可报名"


class NeedAuth(SignupError):
    """未认证用户访问非公开活动（HTTP 403）。"""

    code = "NEED_AUTH"
    http_status = 403
    message = "请先登录后访问该活动"


class ContactLeakError(SignupError):
    """响应中出现联系方式（键名或号码），属于内部缺陷。"""

    code = "CONTACT_LEAK"
    http_status = 500
    message = "响应包含联系方式，已拦截"
