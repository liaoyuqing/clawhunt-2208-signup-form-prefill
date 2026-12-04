"""FastAPI 应用装配。

create_app() 组装路由、异常处理与依赖桩；
全局异常处理把领域异常 SignupError 转成 {code, message} 响应体。
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.mini.signup_form import router as signup_form_router
from app.clients.crm_profile import CrmProfileStub, build_profile_provider
from app.clients.iam import IamAuthenticator
from app.config import load_settings
from app.domain.signup.errors import SignupError


def create_app() -> FastAPI:
    """创建应用实例。"""
    settings = load_settings()
    app = FastAPI(
        title="会员小程序后端",
        version="1.0.0",
        description="工单 2208：报名表单预填接口",
    )
    app.state.settings = settings
    app.state.authenticator = IamAuthenticator(
        mode=settings.iam_mode,
        base_url=settings.iam_base_url,
        token=settings.iam_token,
    )
    app.state.profile_provider = build_profile_provider(
        settings.crm_profile_mode,
        base_url=settings.crm_profile_base_url,
        token=settings.crm_profile_token,
        stub=CrmProfileStub(),
    )
    app.include_router(signup_form_router)

    @app.exception_handler(SignupError)
    async def _handle_signup_error(request: Request, exc: SignupError) -> JSONResponse:
        """领域异常 → 统一 {code, message} 响应体。"""
        return JSONResponse(
            status_code=exc.http_status,
            content={"code": exc.code, "message": exc.message},
        )

    @app.get("/healthz", include_in_schema=False)
    async def _healthz() -> dict[str, str]:
        """健康检查。"""
        return {"status": "ok"}

    return app


app = create_app()
