"""全局配置：pydantic-settings 读取 .env，默认值即为本机可用配置。"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # fastapi/

NO_PROXY_HOSTS = ("opencode.ai", ".opencode.ai", "127.0.0.1", "localhost", "::1")


def _enforce_direct_connection() -> None:
    """本机有 Clash(7897) 系统代理，opencode 网关必须直连，否则会偶发挂死。"""
    for key in ("NO_PROXY", "no_proxy"):
        current = [x.strip() for x in os.environ.get(key, "").split(",") if x.strip()]
        for host in NO_PROXY_HOSTS:
            if host not in current:
                current.append(host)
        os.environ[key] = ",".join(current)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "WMS Agent Service"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # 真实值一律来自 .env（已 gitignore）；仓库内只留占位符
    db_url: str = "mysql+pymysql://root:your_mysql_password@127.0.0.1:3306/wms?charset=utf8mb4"

    llm_base_url: str = "https://opencode.ai/inference/go/openai/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-v4.1-flash"
    llm_session: str = "wms-agent"
    llm_temperature: float = 0.2
    llm_timeout: int = 60

    max_expert_rounds: int = 2
    max_tool_rounds: int = 2

    cors_origins: str = "*"

    @property
    def cors_origin_list(self) -> list[str]:
        raw = (self.cors_origins or "*").strip()
        if raw == "*":
            return ["*"]
        return [x.strip() for x in raw.split(",") if x.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _enforce_direct_connection()
    return Settings()


settings = get_settings()
