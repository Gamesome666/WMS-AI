"""动态 Agent 装配（L2-a · Prompt-only Agent）。

思路
- 内置 8 位专家写死在 `registry.py`，是**代码资产**；
- 管理员在「AI 设置 → 自定义 Agent」里新建的专家存 `sys_agent_def`，是**数据资产**；
- 本模块把后者读出来，按 `sys_agent_tool` 勾选的工具绑定成真正的 LangChain 工具集，
  再由 `supervisor` 一起交给主管调度 —— 发布即生效，不改代码、不重启。

缓存 3 秒：管理员发布/停用后最迟 3 秒生效，避免每轮对话都打库。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from langchain_core.tools import BaseTool
from sqlalchemy import text

from app.agent import http_tool as http_mod
from app.agent import tool_registry
from app.core.db import q_all, tx

CACHE_TTL = 3.0


@dataclass
class DynAgent:
    key: str
    label: str
    description: str
    prompt: str
    tools: list[BaseTool] = field(default_factory=list)
    temperature: float | None = None
    max_rounds: int = 2
    model_override: str = ""
    status: str = "published"


_cache: dict[str, DynAgent] = {}
_cache_at = 0.0


def invalidate() -> None:
    global _cache_at
    _cache_at = 0.0
    http_mod.invalidate()


def resolve_tools(names: list[str], agent_key: str = "") -> list[BaseTool]:
    """按名取工具：先查内置注册表，再查 HTTP 工具（L2-b）。未知名称静默跳过。"""
    out = tool_registry.resolve(names)
    taken = {t.name for t in out}
    http_specs = http_mod.load()
    for n in names:
        spec = http_specs.get(str(n))
        if spec is None or spec.name in taken:
            continue
        out.append(http_mod.build_tool(spec, agent_key=agent_key))
        taken.add(spec.name)
    return out


def load_tool_overrides() -> dict[str, list[BaseTool]]:
    """内置专家额外挂的 HTTP 工具：`sys_agent_tool` 里 agent_key 写内置专家名即可。

    企业里最常见的一种接法——不改代码，给已有的「单据管理专家」加一个外部 TMS 查询工具。
    """
    http_specs = http_mod.load()
    if not http_specs:
        return {}
    try:
        rows = q_all("SELECT agent_key, tool_name FROM sys_agent_tool", {})
    except Exception:  # noqa: BLE001
        return {}
    grouped: dict[str, list[str]] = {}
    for r in rows:
        name = str(r["tool_name"])
        if name in http_specs:
            grouped.setdefault(str(r["agent_key"]), []).append(name)

    out: dict[str, list[BaseTool]] = {}
    for key, names in grouped.items():
        tools = [http_mod.build_tool(http_specs[n], agent_key=key) for n in names if n in http_specs]
        if tools:
            out[key] = tools
    return out


def load(force: bool = False) -> dict[str, DynAgent]:
    """已发布的动态 Agent；DB 异常时返回空（不影响内置团队工作）。"""
    global _cache, _cache_at
    now = time.time()
    if not force and _cache_at and now - _cache_at < CACHE_TTL:
        return _cache

    agents: dict[str, DynAgent] = {}
    try:
        rows = q_all(
            "SELECT agent_key, label, description, system_prompt, model_override,"
            " temperature, max_rounds, status FROM sys_agent_def"
            " WHERE status = 'published' AND role = 'worker' ORDER BY id",
            {},
        )
        bind = q_all("SELECT agent_key, tool_name FROM sys_agent_tool", {})
        by_agent: dict[str, list[str]] = {}
        for b in bind:
            by_agent.setdefault(str(b["agent_key"]), []).append(str(b["tool_name"]))
        for r in rows:
            key = str(r["agent_key"])
            agents[key] = DynAgent(
                key=key,
                label=str(r["label"] or key),
                description=str(r["description"] or "").strip() or f"专家 {key}",
                prompt=str(r["system_prompt"] or "").strip(),
                tools=resolve_tools(by_agent.get(key, []), agent_key=key),
                temperature=float(r["temperature"]) if r.get("temperature") is not None else None,
                max_rounds=int(r.get("max_rounds") or 2),
                model_override=str(r.get("model_override") or ""),
                status=str(r.get("status") or "published"),
            )
    except Exception as exc:  # noqa: BLE001 - 表未建/DB 抖动都不该阻断对话
        print(f"[dynamic] load agents failed: {exc}")
        agents = {}

    _cache = agents
    _cache_at = now
    return agents


# --------------------------------------------------------------------------- #
# 工具目录同步 + 查询
# --------------------------------------------------------------------------- #
def seed_tools() -> int:
    """把代码里的工具元数据 upsert 进 `sys_tool`；新增/下线工具随重启自动对齐。"""
    rows = tool_registry.to_rows()
    if not rows:
        return 0
    sql = (
        "INSERT INTO sys_tool"
        " (tool_name, label, description, args_schema, impl_type, impl_ref, write_access, group_name, enabled)"
        " VALUES (:tool_name, :label, :description, :args_schema, :impl_type, :impl_ref,"
        "  :write_access, :group_name, 1)"
        " ON DUPLICATE KEY UPDATE label=VALUES(label), description=VALUES(description),"
        "  args_schema=VALUES(args_schema), group_name=VALUES(group_name),"
        "  write_access=VALUES(write_access)"
    )
    with tx() as conn:
        for r in rows:
            conn.execute(text(sql), r)
    return len(rows)


def list_tools() -> list[dict[str, Any]]:
    """页面用：DB 目录（含内建同步结果）+ 未登记的工具兜底。"""
    rows = q_all(
        "SELECT tool_name AS toolName, label, description, impl_type AS implType,"
        " write_access AS writeAccess, group_name AS groupName, enabled"
        " FROM sys_tool ORDER BY group_name, tool_name",
        {},
    )
    known = {str(r["toolName"]) for r in rows}
    for r in tool_registry.to_rows():
        if r["tool_name"] in known:
            continue
        rows.append(
            {
                "toolName": r["tool_name"],
                "label": r["label"],
                "description": r["description"],
                "implType": r["impl_type"],
                "writeAccess": r["write_access"],
                "groupName": r["group_name"],
                "enabled": 1,
            }
        )
    return rows


# --------------------------------------------------------------------------- #
# 试运行：不落 ai_execution_step，直接跑一次「LLM → 工具 → 结论」
# --------------------------------------------------------------------------- #
async def try_run(agent: DynAgent, question: str, max_rounds: int = 2) -> dict[str, Any]:
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

    from app.agent.workers import WORKER_MAX_TOKENS, WORKER_TEMPERATURE, message_text
    from app.core.llm import get_llm

    if not agent.tools:
        return {"ok": False, "message": "该 Agent 未绑定任何工具，无法试运行"}

    tool_map = {t.name: t for t in agent.tools}
    llm = get_llm(
        temperature=WORKER_TEMPERATURE if agent.temperature is None else agent.temperature,
        max_tokens=max(WORKER_MAX_TOKENS, 600),
        model=agent.model_override or None,
    ).bind_tools(agent.tools)
    messages: list[Any] = [SystemMessage(content=agent.prompt), HumanMessage(content=question)]
    used: list[str] = []
    answer = ""
    try:
        for _ in range(max(1, max_rounds)):
            ai: AIMessage = await llm.ainvoke(messages)
            calls = getattr(ai, "tool_calls", None) or []
            if not calls:
                answer = message_text(ai).strip()
                break
            messages.append(ai)
            for call in calls:
                name = call.get("name") or ""
                handle_args = call.get("args") or {}
                tool = tool_map.get(name)
                if tool is None:
                    result = f"未注册工具 {name}"
                else:
                    result = await tool.ainvoke(handle_args)
                used.append(name)
                messages.append(
                    ToolMessage(content=str(result), tool_call_id=call.get("id") or name)
                )
        if not answer:
            final = await get_llm(
                temperature=WORKER_TEMPERATURE,
                max_tokens=WORKER_MAX_TOKENS,
                model=agent.model_override or None,
            ).ainvoke(messages)
            answer = message_text(final).strip()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"试运行失败：{exc}", "toolsUsed": used}
    return {"ok": True, "answer": answer or "（未返回内容）", "toolsUsed": used}
