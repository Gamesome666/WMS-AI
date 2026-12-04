"""FastAPI 应用入口：CORS、路由挂载、/health。"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.core.config import settings
from app.core.db import ping
from app.core import runtime_config
from app.routers import agents_admin, chat, http_admin, kb, sessions

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
# httpx 每次请求都打一条 INFO，压到 WARNING 保持日志清爽
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("wms.agent")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("WMS Agent Service v%s starting", __version__)
    logger.info("DB reachable: %s", ping())
    # 团队编制 upsert 进 sys_agent_config（只补缺，不覆盖管理员改过的值）
    try:
        from app.agent.registry import TEAM

        defaults = [
            {"key": t["key"], "label": t["label"], "role": t["role"], "order": 10 + i * 10}
            for i, t in enumerate(TEAM)
            if t["role"] != "manager"
        ]
        added = runtime_config.seed_agent_configs(defaults)
        runtime_config.invalidate()
        logger.info("agent config seeded: +%s rows", added)
    except Exception as exc:  # noqa: BLE001 - 建表脚本没跑过时不应阻断启动
        logger.warning("seed agent config skipped: %s", exc)
    # 工具目录同步：代码里的内建工具 → sys_tool（管理员页面才能看见、勾选）
    try:
        from app.agent import dynamic as dyn_mod

        n = dyn_mod.seed_tools()
        logger.info("sys_tool synced: %s tools", n)
    except Exception as exc:  # noqa: BLE001 - 06 脚本没跑过时跳过
        logger.warning("sys_tool sync skipped: %s", exc)
    # L2-b：管理员注册的外部 HTTP 工具也进 sys_tool，勾选 UI 复用
    try:
        from app.agent import http_tool as http_mod

        n_http = http_mod.seed_tools()
        logger.info("sys_tool http tools synced: %s", n_http)
    except Exception as exc:  # noqa: BLE001 - 07 脚本没跑过时跳过
        logger.warning("http tool sync skipped: %s", exc)
    rt = runtime_config.current(force=True)
    logger.info(
        "LLM config in use: %s / %s (rag=%s)",
        rt.llm.config_name,
        rt.llm.model,
        rt.flag("rag_enabled", True),
    )
    yield
    logger.info("WMS Agent Service stopped")


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description="智能仓储 WMS · Python 多 Agent 服务（FastAPI + LangChain + LangGraph）",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

app.include_router(chat.router)
app.include_router(sessions.router)
app.include_router(kb.router)
app.include_router(agents_admin.router)
app.include_router(http_admin.router)


@app.get("/health")
def health() -> dict[str, str]:
    db_ok = "ok" if ping() else "error"
    return {
        "status": "ok" if db_ok == "ok" else "degraded",
        "model": runtime_config.current().llm.model,
        "llmConfig": runtime_config.current().llm.config_name,
        "ragEnabled": "1" if runtime_config.current().flag("rag_enabled", True) else "0",
        "db": db_ok,
    }


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "version": __version__,
        "model": settings.llm_model,
        "docs": "/docs",
        "chat": "POST /api/agent/chat",
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"message": f"服务内部错误：{exc}"})
