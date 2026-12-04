"""自定义 Agent 管理接口（管理员「AI 设置 → 自定义 Agent」）。

- GET    /api/agent/agents/tools            工具目录（内建工具随服务启动自动同步）
- GET    /api/agent/agents                  自定义 Agent 列表（含绑定的工具）
- GET    /api/agent/agents/{id}             详情
- POST   /api/agent/agents                  新建（默认 draft，不参与调度）
- PUT    /api/agent/agents/{id}             编辑
- POST   /api/agent/agents/{id}/status      draft / published / disabled
- POST   /api/agent/agents/{id}/try         试运行（不落日志，直接跑一次）
- DELETE /api/agent/agents/{id}             删除（内置项拒删）

发布即生效：supervisor 每轮装配时会读最新数据（3 秒缓存），无需重启服务。
"""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Body, Query
from sqlalchemy import text

from app.agent import dynamic, tool_registry
from app.core.db import q_all, q_one, tx

router = APIRouter(prefix="/api/agent/agents", tags=["agents-admin"])

_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
_STATUS = ("draft", "published", "disabled")
RESERVED = {"supervisor", "planner"}


def _agent_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "agentKey": row["agent_key"],
        "label": row["label"],
        "role": row["role"],
        "description": row["description"],
        "systemPrompt": row["system_prompt"],
        "modelOverride": row.get("model_override") or "",
        "temperature": float(row["temperature"]) if row.get("temperature") is not None else None,
        "maxRounds": int(row.get("max_rounds") or 2),
        "status": row.get("status") or "draft",
        "builtin": int(row.get("builtin") or 0),
        "createdBy": row.get("created_by") or "",
        "updateTime": str(row.get("update_time") or ""),
    }


def _load_one(agent_id: int) -> dict[str, Any] | None:
    row = q_one(
        "SELECT id, agent_key, label, role, description, system_prompt, model_override,"
        " temperature, max_rounds, status, builtin, created_by, update_time"
        " FROM sys_agent_def WHERE id = :i",
        {"i": agent_id},
    )
    if not row:
        return None
    out = _agent_row(row)
    out["tools"] = [
        str(r["tool_name"])
        for r in q_all(
            "SELECT tool_name FROM sys_agent_tool WHERE agent_key = :k ORDER BY tool_name",
            {"k": row["agent_key"]},
        )
    ]
    return out


def _write_tools(conn: Any, agent_key: str, tools: list[str]) -> list[str]:
    # 目录里既有内建工具，也有 L2-b 注册的 HTTP 工具（sys_tool.impl_type='http'）
    known = {str(r["toolName"]) for r in dynamic.list_tools()}
    clean = [str(t) for t in tools if str(t) in known]
    conn.execute(text("DELETE FROM sys_agent_tool WHERE agent_key = :k"), {"k": agent_key})
    for name in clean:
        conn.execute(
            text("INSERT INTO sys_agent_tool (agent_key, tool_name) VALUES (:k, :t)"),
            {"k": agent_key, "t": name},
        )
    return clean


def _validate(payload: dict[str, Any], *, creating: bool) -> str | None:
    if creating:
        key = str(payload.get("agentKey") or "").strip()
        if not _KEY_RE.match(key):
            return "agentKey 需为小写字母开头的 3-64 位英文/数字/下划线"
        if key in RESERVED:
            return f"{key} 是保留名"
        if q_one("SELECT id FROM sys_agent_def WHERE agent_key = :k", {"k": key}):
            return f"agentKey {key} 已存在"
    if not str(payload.get("label") or "").strip():
        return "中文名不能为空"
    if len(str(payload.get("description") or "").strip()) < 8:
        return "派单描述太短（主管靠它决定何时找你，至少 8 个字）"
    if len(str(payload.get("systemPrompt") or "").strip()) < 20:
        return "system prompt 太短，至少 20 个字"
    status = str(payload.get("status") or "draft")
    if status not in _STATUS:
        return "status 只能是 draft / published / disabled"
    return None


@router.get("/tools")
def tools() -> list[dict[str, Any]]:
    return dynamic.list_tools()


@router.get("")
def agents() -> list[dict[str, Any]]:
    rows = q_all(
        "SELECT id, agent_key, label, role, description, system_prompt, model_override,"
        " temperature, max_rounds, status, builtin, created_by, update_time"
        " FROM sys_agent_def ORDER BY status = 'published' DESC, id",
        {},
    )
    bind: dict[str, list[str]] = {}
    for r in q_all("SELECT agent_key, tool_name FROM sys_agent_tool", {}):
        bind.setdefault(str(r["agent_key"]), []).append(str(r["tool_name"]))
    out = []
    for r in rows:
        item = _agent_row(r)
        item["tools"] = sorted(bind.get(item["agentKey"], []))
        out.append(item)
    return out


@router.get("/{agent_id}")
def agent_detail(agent_id: int) -> dict[str, Any]:
    item = _load_one(agent_id)
    if not item:
        return {"ok": False, "message": f"Agent {agent_id} 不存在"}
    return {"ok": True, "agent": item}


@router.post("")
def agent_create(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    err = _validate(payload, creating=True)
    if err:
        return {"ok": False, "message": err}
    key = str(payload["agentKey"]).strip()
    with tx() as conn:
        conn.execute(
            text(
                "INSERT INTO sys_agent_def"
                " (agent_key, label, role, description, system_prompt, model_override,"
                "  temperature, max_rounds, status, builtin, created_by)"
                " VALUES (:k, :label, 'worker', :desc, :prompt, :model, :temp, :rounds, :status, 0, :who)"
            ),
            {
                "k": key,
                "label": str(payload["label"]).strip(),
                "desc": str(payload["description"]).strip(),
                "prompt": str(payload["systemPrompt"]).strip(),
                "model": (str(payload.get("modelOverride") or "").strip() or None),
                "temp": payload.get("temperature"),
                "rounds": int(payload.get("maxRounds") or 2),
                "status": str(payload.get("status") or "draft"),
                "who": str(payload.get("createdBy") or "admin"),
            },
        )
        used = _write_tools(conn, key, payload.get("tools") or [])
    dynamic.invalidate()
    row = q_one("SELECT id FROM sys_agent_def WHERE agent_key = :k", {"k": key})
    return {"ok": True, "agent": _load_one(int(row["id"])) if row else None, "tools": used}


@router.put("/{agent_id}")
def agent_update(agent_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    old = _load_one(agent_id)
    if not old:
        return {"ok": False, "message": f"Agent {agent_id} 不存在"}
    merged = {**old, **payload}
    err = _validate({**merged, "agentKey": old["agentKey"]}, creating=False)
    if err:
        return {"ok": False, "message": err}
    with tx() as conn:
        conn.execute(
            text(
                "UPDATE sys_agent_def SET label = :label, description = :desc,"
                " system_prompt = :prompt, model_override = :model, temperature = :temp,"
                " max_rounds = :rounds, status = :status WHERE id = :i"
            ),
            {
                "label": str(merged["label"]).strip(),
                "desc": str(merged["description"]).strip(),
                "prompt": str(merged["systemPrompt"]).strip(),
                "model": (str(merged.get("modelOverride") or "").strip() or None),
                "temp": merged.get("temperature"),
                "rounds": int(merged.get("maxRounds") or 2),
                "status": str(merged.get("status") or old["status"]),
                "i": agent_id,
            },
        )
        if "tools" in payload:
            _write_tools(conn, old["agentKey"], payload.get("tools") or [])
    dynamic.invalidate()
    return {"ok": True, "agent": _load_one(agent_id)}


@router.post("/{agent_id}/status")
def agent_status(agent_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    status = str(payload.get("status") or "").strip()
    if status not in _STATUS:
        return {"ok": False, "message": "status 只能是 draft / published / disabled"}
    old = _load_one(agent_id)
    if not old:
        return {"ok": False, "message": f"Agent {agent_id} 不存在"}
    if status == "published" and not old.get("tools"):
        return {"ok": False, "message": "还没有绑定任何工具，发布后无法工作"}
    with tx() as conn:
        conn.execute(
            text("UPDATE sys_agent_def SET status = :s WHERE id = :i"),
            {"s": status, "i": agent_id},
        )
    dynamic.invalidate()
    return {"ok": True, "agent": _load_one(agent_id)}


@router.post("/{agent_id}/try")
async def agent_try(
    agent_id: int,
    payload: dict[str, Any] = Body(...),
    topK: int = Query(0, ge=0, le=20),
) -> dict[str, Any]:
    item = _load_one(agent_id)
    if not item:
        return {"ok": False, "message": f"Agent {agent_id} 不存在"}
    question = str(payload.get("question") or "").strip()
    if not question:
        return {"ok": False, "message": "请输入试运行问题"}
    agent = dynamic.DynAgent(
        key=item["agentKey"],
        label=item["label"],
        description=item["description"],
        prompt=item["systemPrompt"],
        tools=dynamic.resolve_tools(item.get("tools") or [], agent_key=item["agentKey"]),
        temperature=item.get("temperature"),
        max_rounds=int(item.get("maxRounds") or 2),
        model_override=item.get("modelOverride") or "",
    )
    result = await dynamic.try_run(agent, question)
    result["agent"] = {"agentKey": agent.key, "label": agent.label}
    return result


@router.delete("/{agent_id}")
def agent_delete(agent_id: int) -> dict[str, Any]:
    item = _load_one(agent_id)
    if not item:
        return {"ok": False, "message": f"Agent {agent_id} 不存在"}
    if item["builtin"]:
        return {"ok": False, "message": "内置 Agent 不能删除，可改为 disabled"}
    with tx() as conn:
        conn.execute(text("DELETE FROM sys_agent_tool WHERE agent_key = :k"), {"k": item["agentKey"]})
        conn.execute(text("DELETE FROM sys_agent_def WHERE id = :i"), {"i": agent_id})
    dynamic.invalidate()
    return {"ok": True, "agentKey": item["agentKey"]}
