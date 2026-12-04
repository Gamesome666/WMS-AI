"""ChatOpenAI 工厂：配置来自「AI 设置 → 模型配置」（数据库），改完 3 秒内生效。

- base_url / api_key / model / temperature / max_tokens 全部读 `sys_llm_config` 的默认行；
- 某位专家配了 `model_override` / `temperature` 时按专家覆盖；
- httpx 客户端按 (base_url, timeout) 缓��，管理员切换网关时自动重建；
- `trust_env=False` + `x-opencode-session` 头是接这个网关的硬要求。
"""

from __future__ import annotations

import threading
from typing import Any

import httpx
from langchain_openai import ChatOpenAI

from app.core import runtime_config
from app.core.config import settings

_lock = threading.Lock()
_CLIENT_CACHE: dict[tuple[str, float], tuple[httpx.Client, httpx.AsyncClient]] = {}


def _clients(base_url: str, timeout_s: float) -> tuple[httpx.Client, httpx.AsyncClient]:
    key = (base_url, round(timeout_s, 1))
    with _lock:
        pair = _CLIENT_CACHE.get(key)
        if pair is None:
            timeout = httpx.Timeout(timeout_s, connect=15.0)
            pair = (
                httpx.Client(trust_env=False, timeout=timeout),
                httpx.AsyncClient(trust_env=False, timeout=timeout),
            )
            _CLIENT_CACHE[key] = pair
        return pair


def get_llm(
    *,
    streaming: bool = False,
    temperature: float | None = None,
    model: str | None = None,
    max_tokens: int | None = None,
    agent_key: str | None = None,
) -> ChatOpenAI:
    rt = runtime_config.current()
    cfg = rt.llm
    agent = rt.agent(agent_key) if agent_key else None

    use_model = (
        model
        or (agent.model_override if agent and agent.model_override else "")
        or cfg.model
        or settings.llm_model
    )
    use_temp = temperature
    if use_temp is None:
        if agent is not None and agent.temperature is not None:
            use_temp = agent.temperature
        else:
            use_temp = cfg.temperature
    use_tokens = max_tokens if max_tokens is not None else (cfg.max_tokens or None)
    base_url = cfg.base_url or settings.llm_base_url
    api_key = cfg.api_key or settings.llm_api_key
    timeout_s = cfg.timeout_s or float(settings.llm_timeout or 60)

    sync_client, async_client = _clients(base_url, timeout_s)
    headers: dict[str, Any] = {"x-opencode-session": settings.llm_session}

    return ChatOpenAI(
        base_url=base_url,
        api_key=api_key,
        model=use_model,
        temperature=use_temp,
        max_tokens=use_tokens,
        timeout=timeout_s,
        max_retries=2,
        default_headers=headers,
        http_client=sync_client,
        http_async_client=async_client,
        http_socket_options=(),
        streaming=streaming,
    )


def describe() -> dict[str, Any]:
    """给管理页/健康检查用：当前生效的是哪套配置（不含 key 明文）。"""
    rt = runtime_config.current()
    cfg = rt.llm
    key = cfg.api_key or ""
    masked = f"{key[:6]}****{key[-4:]}" if len(key) > 12 else ("****" if key else "")
    return {
        "configId": cfg.config_id,
        "configName": cfg.config_name,
        "provider": cfg.provider,
        "baseUrl": cfg.base_url,
        "apiKeyMasked": masked,
        "model": cfg.model,
        "temperature": cfg.temperature,
        "maxTokens": cfg.max_tokens,
        "timeoutS": cfg.timeout_s,
    }
