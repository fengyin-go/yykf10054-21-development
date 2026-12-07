"""故障诊断台 后端服务入口。

启动：uvicorn app.main:app --host 127.0.0.1 --port 8000
健康检查：GET /api/health
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routers import ROUTERS
from app.store import store
from app.thermal_evidence.router import alias_router as thermal_alias_router
from app.thermal_evidence.router import router as thermal_evidence_router
from app.thermal_evidence.service import BusinessError, NotFoundError

app = FastAPI(title="故障诊断台", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(NotFoundError)
async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"ok": False, "message": exc.message, "code": exc.code})


@app.exception_handler(BusinessError)
async def business_error_handler(request: Request, exc: BusinessError) -> JSONResponse:
    """业务规则失败统一返回 400 与稳定 code，前端按 message/code 提示。"""
    return JSONResponse(
        status_code=400,
        content={"ok": False, "message": exc.message, "code": exc.code, **exc.extra},
    )


@app.get("/api/health")
def health() -> dict[str, object]:
    """健康检查：确认服务已经监听、示例数据已经就绪。"""
    return {"ok": True, "app": settings.app_name, "modules": len(store.module_names())}


@app.get("/api/overview")
def overview() -> dict[str, object]:
    """运营概览：把各业务模块的待处理量汇总成看板卡片。"""
    return store.overview()


# 热像依据专用接口（/api/thermal-evidence/...）先于通用资源路由注册，
# 避免 /api/{module}/{entry_id} 这类动态路径产生歧义。
app.include_router(thermal_evidence_router)
# 既有 thermal 模块命名空间下的兼容别名（/api/thermal/evidence/...）。
app.include_router(thermal_alias_router)

# 资源路由含 /api/{module}，必须放在 health / overview 之后注册，
# 否则固定路径会被动态路径抢先匹配。
for module in ROUTERS:
    app.include_router(module.router)
