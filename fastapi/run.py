"""本地启动入口：python run.py → http://127.0.0.1:8000"""

from __future__ import annotations

import os

from app.core.config import settings

# 直连 LLM 网关，别被本机 Clash(7897) 系统代理接管
os.environ.setdefault("NO_PROXY", "opencode.ai,127.0.0.1,localhost")
os.environ.setdefault("no_proxy", "opencode.ai,127.0.0.1,localhost")

import uvicorn  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
        log_level="info",
    )
