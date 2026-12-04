"""L2-b · HTTP 工具管理接口（管理员「AI 设置 → HTTP 工具」）。

- GET    /api/agent/http-tools              列表
- GET    /api/agent/http-tools/{id}         详情
- POST   /api/agent/http-tools              新建（默认 draft，不参与调度）
- PUT    /api/agent/http-tools/{id}         编辑
- POST   /api/agent/http-tools/{id}/status  draft / published / disabled
- POST   /api/agent/http-tools/{id}/test    真发一次请求，回传 status/耗时/预览
- DELETE /api/agent/http-tools/{id}         删除（连带解绑 sys_agent_tool）

保存/发布后写 `sys_tool`（impl_type='http'），所以「自定义 Agent 勾工具」的 UI 直接复用。
"""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Body
from sqlalchemy import text

from app.agent import dynamic, http_tool, tool_registry
from app.core.db import q_all, q_one, tx

router = APIRouter(prefix="/api/agent/http-tools", tags=["http-tools"])

_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
_STATUS = ("draft", "published", "disabled")
_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def _row(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(r["id"]),
        "toolName": r["tool_name"],
        "label": r.get("label") or "",
        "description": r.get("description") or "",
        "method": r.get("method") or "GET",
        "urlTemplate": r.get("url_template") or "",
        "headersJson": r.get("headers_json") or "",
        "queryJson": r.get("query_json") or "",
        "bodyTemplate": r.get("body_template") or "",
        "paramHints": r.get("param_hints") or "",
        "responsePath": r.get("response_path") or "",
        "timeoutMs": int(r.get("timeout_ms") or 8000),
        "maxChars": int(r.get("max_chars") or 4000),
        "readOnly": bool(int(r.get("read_only") or 0)),
        "allowPrivate": bool(int(r.get("allow_private") or 0)),
        "status": r.get("status") or "draft",
        "updateTime": str(r.get("update_time") or ""),
        "params": http_tool._row_to_tool(r).params,
    }


_SELECT = (
    "SELECT id, tool_name, label, description, method, url_template, headers_json, query_json,"
    " body_template, param_hints, response_path, timeout_ms, max_chars, read_only,"
    " allow_private, status, update_time FROM sys_http_tool"
)


def _load_one(tool_id: int) -> dict[str, Any] | None:
    row = q_one(_SELECT + " WHERE id = :i", {"i": int(tool_id)})
    return _row(row) if row else None


def _check_json(raw: Any, field: str) -> str | None:
    text_value = str(raw or "").strip()
    if not text_value:
        return None
    try:
        data = json.loads(text_value)
    except Exception:  # noqa: BLE001
        return f"{field} 不是合法 JSON"
    if not isinstance(data, dict):
        return f"{field} 必须是 JSON 对象，例如 {{\"key\":\"value\"}}"
    return None


def _validate(payload: dict[str, Any], *, creating: bool, old_id: int | None = None) -> str | None:
    name = str(payload.get("toolName") or "").strip()
    if creating:
        if not _KEY_RE.match(name):
            return "工具名需为小写字母开头的 3-64 位英文/数字/下划线（LLM 靠它调用）"
        if q_one("SELECT id FROM sys_http_tool WHERE tool_name = :n", {"n": name}):
            return f"工具名 {name} 已存在"
        if name in tool_registry.TOOLS:
            return f"工具名 {name} 与内置工具重名，换一个（例如 {name}_ext）"
    url = str(payload.get("urlTemplate") or "").strip()
    if not url:
        return "URL 模板不能为空"
    if not url.lower().startswith(("http://", "https://")):
        return "URL 必须以 http:// 或 https:// 开头"
    if str(payload.get("method") or "GET").upper() not in _METHODS:
        return "method 只能是 GET/POST/PUT/PATCH/DELETE"
    if len(str(payload.get("description") or "").strip()) < 8:
        return "派单描述太短（专家靠它决定何时调这个接口，至少 8 个字）"
    for field, label in (
        ("headersJson", "Headers"),
        ("queryJson", "默认 Query"),
        ("paramHints", "参数说明"),
    ):
        err = _check_json(payload.get(field), label)
        if err:
            return err
    if not old_id and str(payload.get("status") or "draft") not in _STATUS:
        return "status 只能是 draft / published / disabled"
    return None



@router.get("")
def list_tools() -> list[dict[str, Any]]:
    return [_row(r) for r in q_all(_SELECT + " ORDER BY id", {})]


@router.get("/{tool_id}")
def detail(tool_id: int) -> dict[str, Any]:
    item = _load_one(tool_id)
    if not item:
        return {"ok": False, "message": f"HTTP 工具 {tool_id} 不存在"}
    item["logs"] = q_all(
        "SELECT status_code AS statusCode, ok, duration_ms AS durationMs, error,"
        " create_time AS createTime FROM sys_http_tool_log WHERE tool_name = :n"
        " ORDER BY id DESC LIMIT 10",
        {"n": item["toolName"]},
    )
    return {"ok": True, "tool": item}


@router.post("")
def create(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    err = _validate(payload, creating=True)
    if err:
        return {"ok": False, "message": err}
    name = str(payload["toolName"]).strip()
    with tx() as conn:
        conn.execute(
            text(
                "INSERT INTO sys_http_tool"
                " (tool_name, label, description, method, url_template, headers_json, query_json,"
                "  body_template, param_hints, response_path, timeout_ms, max_chars, read_only,"
                "  allow_private, status, enabled, created_by)"
                " VALUES (:n, :label, :desc, :method, :url, :headers, :query, :body, :hints,"
                "  :path, :timeout, :maxchars, :ro, :priv, :status, 1, :who)"
            ),
            _bind(payload, name, "admin"),
        )
    http_tool.seed_tools()
    dynamic.invalidate()
    return {"ok": True, "tool": _after(name)}


def _bind(payload: dict[str, Any], name: str, who: str) -> dict[str, Any]:
    return {
        "n": name,
        "label": str(payload.get("label") or name).strip()[:64],
        "desc": str(payload.get("description") or "").strip(),
        "method": str(payload.get("method") or "GET").upper(),
        "url": str(payload.get("urlTemplate") or "").strip(),
        "headers": str(payload.get("headersJson") or "").strip() or None,
        "query": str(payload.get("queryJson") or "").strip() or None,
        "body": str(payload.get("bodyTemplate") or "").strip() or None,
        "hints": str(payload.get("paramHints") or "").strip() or None,
        "path": str(payload.get("responsePath") or "").strip()[:128],
        "timeout": max(1000, min(int(payload.get("timeoutMs") or 8000), 60000)),
        "maxchars": max(200, min(int(payload.get("maxChars") or 4000), 20000)),
        "ro": 1 if payload.get("readOnly", True) else 0,
        "priv": 1 if payload.get("allowPrivate", False) else 0,
        "status": str(payload.get("status") or "draft"),
        "who": who,
    }


def _after(name: str) -> dict[str, Any] | None:
    row = q_one("SELECT id FROM sys_http_tool WHERE tool_name = :n", {"n": name})
    return _load_one(int(row["id"])) if row else None


@router.put("/{tool_id}")
def update(tool_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    old = _load_one(tool_id)
    if not old:
        return {"ok": False, "message": f"HTTP 工具 {tool_id} 不存在"}
    merged = {**old, **payload, "toolName": old["toolName"]}
    err = _validate(merged, creating=False, old_id=tool_id)
    if err:
        return {"ok": False, "message": err}
    data = _bind(merged, old["toolName"], "admin")
    with tx() as conn:
        conn.execute(
            text(
                "UPDATE sys_http_tool SET label = :label, description = :desc, method = :method,"
                " url_template = :url, headers_json = :headers, query_json = :query,"
                " body_template = :body, param_hints = :hints, response_path = :path,"
                " timeout_ms = :timeout, max_chars = :maxchars, read_only = :ro,"
                " allow_private = :priv, status = :status WHERE id = :i"
            ),
            {**data, "i": tool_id},
        )
    http_tool.seed_tools()
    dynamic.invalidate()
    return {"ok": True, "tool": _load_one(tool_id)}


@router.post("/{tool_id}/status")
def set_status(tool_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    status = str(payload.get("status") or "").strip()
    if status not in _STATUS:
        return {"ok": False, "message": "status 只能是 draft / published / disabled"}
    old = _load_one(tool_id)
    if not old:
        return {"ok": False, "message": f"HTTP 工具 {tool_id} 不存在"}
    with tx() as conn:
        conn.execute(
            text("UPDATE sys_http_tool SET status = :s, enabled = :e WHERE id = :i"),
            {"s": status, "e": 1 if status == "published" else 0, "i": tool_id},
        )
    http_tool.seed_tools()
    dynamic.invalidate()
    return {"ok": True, "tool": _load_one(tool_id)}


@router.post("/{tool_id}/test")
def test(tool_id: int, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:  # noqa: B006
    spec = http_tool.get(tool_id)
    if not spec:
        return {"ok": False, "message": f"HTTP 工具 {tool_id} 不存在"}
    args = payload.get("args") if isinstance(payload, dict) else None
    if not isinstance(args, dict):
        args = {}
    # 测试不受发布状态限制，但必须过同一套安全校验
    try:
        result = http_tool.call(spec, {str(k): str(v) for k, v in args.items()})
    except http_tool.HttpToolError as exc:
        # 被白名单 / 私网策略 / 缺参挡下来：这是预期结果，不是 500
        return {"ok": False, "status": 0, "blocked": True, "error": str(exc)}
    result["tool"] = {"toolName": spec.name, "method": spec.method, "params": spec.params}
    return result


@router.delete("/{tool_id}")
def remove(tool_id: int) -> dict[str, Any]:
    old = _load_one(tool_id)
    if not old:
        return {"ok": False, "message": f"HTTP 工具 {tool_id} 不存在"}
    with tx() as conn:
        conn.execute(
            text("DELETE FROM sys_agent_tool WHERE tool_name = :n"), {"n": old["toolName"]}
        )
        conn.execute(text("DELETE FROM sys_http_tool WHERE id = :i"), {"i": tool_id})
    http_tool.seed_tools()
    dynamic.invalidate()
    return {"ok": True, "toolName": old["toolName"]}
