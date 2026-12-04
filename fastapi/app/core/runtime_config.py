"""运行期配置：让管理员在「AI 设置」里改的东西**不用重启就生效**。

三层优先级：
1. `sys_llm_config`（is_default=1 且 enabled=1）—— 模型、地址、key、温度、max_tokens
2. `sys_ai_setting` —— RAG 开关、召回条数、历史条数等键值
3. `sys_agent_config` —— 每个专家/技能是否启用、模型覆盖、温度、轮次、prompt 覆盖
4. 兜底：`app/core/config.py` 里的 .env 默认值

每次读取有 3 秒 TTL 缓存，避免一轮对话里反复查库；管理员改完最多 3 秒生效。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.core.db import q_all, q_one

TTL_SECONDS = 3.0

_lock = threading.Lock()
_cache: dict[str, Any] = {}
_cache_at: float = 0.0


@dataclass
class LlmRuntime:
    config_id: int = 0
    config_name: str = "env 默认"
    provider: str = "openai-compatible"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    embedding_model: str = ""
    temperature: float = 0.2
    max_tokens: int = 1600
    timeout_s: float = 60.0

    @property
    def usable(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)


@dataclass
class AgentRuntime:
    key: str
    label: str = ""
    role: str = "worker"
    enabled: bool = True
    model_override: str = ""
    temperature: float | None = None
    max_rounds: int = 2
    system_prompt: str = ""
    dispatch_hint: str = ""
    dispatch_order: int = 100

    @property
    def prompt_override(self) -> str | None:
        text = (self.system_prompt or "").strip()
        return text or None


@dataclass
class Runtime:
    llm: LlmRuntime = field(default_factory=LlmRuntime)
    settings: dict[str, Any] = field(default_factory=dict)
    agents: dict[str, AgentRuntime] = field(default_factory=dict)

    # ---- 便捷读取 ----
    def get(self, key: str, default: Any = None) -> Any:
        return self.settings.get(key, default)

    def flag(self, key: str, default: bool = True) -> bool:
        v = self.settings.get(key)
        if v is None:
            return default
        return str(v).strip() in ("1", "true", "True", "yes", "on")

    def number(self, key: str, default: float) -> float:
        try:
            return float(self.settings.get(key, default))
        except (TypeError, ValueError):
            return default

    def agent(self, key: str) -> AgentRuntime:
        return self.agents.get(key) or AgentRuntime(key=key)

    def agent_enabled(self, key: str) -> bool:
        return self.agent(key).enabled


def _load() -> Runtime:
    rt = Runtime()

    # ---- 1) LLM 配置 ----
    try:
        row = q_one(
            "SELECT id, config_name, provider, base_url, api_key, model, embedding_model,"
            " temperature, max_tokens, timeout_ms FROM sys_llm_config"
            " WHERE is_default = 1 AND enabled = 1 ORDER BY id LIMIT 1",
            {},
        )
    except Exception:  # noqa: BLE001 - 表还没建时回落 .env
        row = None

    if row:
        rt.llm = LlmRuntime(
            config_id=int(row["id"]),
            config_name=str(row["config_name"] or ""),
            provider=str(row["provider"] or "openai-compatible"),
            base_url=str(row["base_url"] or "").rstrip("/"),
            api_key=str(row["api_key"] or ""),
            model=str(row["model"] or ""),
            embedding_model=str(row["embedding_model"] or ""),
            temperature=float(row["temperature"] or 0.2),
            max_tokens=int(row["max_tokens"] or 1600),
            timeout_s=max(5.0, float(row["timeout_ms"] or 60000) / 1000.0),
        )
    if not rt.llm.usable:
        rt.llm = LlmRuntime(
            config_name="env 默认",
            base_url=settings.llm_base_url.rstrip("/"),
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=int(getattr(settings, "llm_max_tokens", 1600) or 1600),
            timeout_s=float(settings.llm_timeout or 60),
        )

    # ---- 2) 全局设置 ----
    try:
        for r in q_all("SELECT setting_key, setting_value FROM sys_ai_setting", {}):
            rt.settings[str(r["setting_key"])] = r["setting_value"]
    except Exception:  # noqa: BLE001
        pass
    if not rt.settings:
        rt.settings = {
            "rag_enabled": "1",
            "rag_top_k": "4",
            "rag_min_score": "0.18",
            "embedding_provider": "local",
            "chat_history_limit": "10",
            "expert_parallel": "1",
        }

    # ---- 3) Agent 配置 ----
    try:
        rows = q_all(
            "SELECT agent_key, agent_label, role, enabled, model_override, temperature,"
            " max_rounds, system_prompt, dispatch_hint, dispatch_order FROM sys_agent_config",
            {},
        )
    except Exception:  # noqa: BLE001
        rows = []
    for r in rows:
        key = str(r["agent_key"])
        rt.agents[key] = AgentRuntime(
            key=key,
            label=str(r["agent_label"] or ""),
            role=str(r["role"] or "worker"),
            enabled=int(r["enabled"] or 0) == 1,
            model_override=str(r["model_override"] or ""),
            temperature=None if r["temperature"] is None else float(r["temperature"]),
            max_rounds=int(r["max_rounds"] or 2),
            system_prompt=str(r["system_prompt"] or ""),
            dispatch_hint=str(r["dispatch_hint"] or ""),
            dispatch_order=int(r["dispatch_order"] or 100),
        )
    return rt


def current(force: bool = False) -> Runtime:
    global _cache, _cache_at
    now = time.monotonic()
    with _lock:
        if not force and _cache and (now - _cache_at) < TTL_SECONDS:
            return _cache["rt"]  # type: ignore[return-value]
        rt = _load()
        _cache = {"rt": rt}
        _cache_at = now
        return rt


def invalidate() -> None:
    """管理员保存配置后由接口调用，下一次请求立即重建缓存。"""
    global _cache_at
    with _lock:
        _cache_at = 0.0


def enabled_agent_keys(keys: list[str]) -> list[str]:
    rt = current()
    return [k for k in keys if rt.agent_enabled(k)]


def seed_agent_configs(defaults: list[dict[str, Any]]) -> int:
    """把代码里的团队编制 upsert 进 sys_agent_config（只补缺，不覆盖管理员改过的值）。"""
    inserted = 0
    from app.core.db import tx

    with tx() as conn:
        from sqlalchemy import text

        for item in defaults:
            row = conn.execute(
                text("SELECT id FROM sys_agent_config WHERE agent_key = :k"),
                {"k": item["key"]},
            ).first()
            if row:
                conn.execute(
                    text(
                        "UPDATE sys_agent_config SET agent_label = :l, role = :r WHERE agent_key = :k"
                    ),
                    {"l": item["label"], "r": item["role"], "k": item["key"]},
                )
                continue
            conn.execute(
                text(
                    "INSERT INTO sys_agent_config"
                    " (agent_key, agent_label, role, enabled, max_rounds, dispatch_order, dispatch_hint)"
                    " VALUES (:k, :l, :r, 1, :mr, :ord, :hint)"
                ),
                {
                    "k": item["key"],
                    "l": item["label"],
                    "r": item["role"],
                    "mr": 0 if item["role"] == "skill" else 2,
                    "ord": item.get("order", 100),
                    "hint": item.get("hint", ""),
                },
            )
            inserted += 1
    return inserted
