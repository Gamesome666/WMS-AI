"""会话 / 消息 / 执行步骤接口（契约 10.1）。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.agent.registry import get_team
from app.core.config import settings
from app.core.db import execute, q_all, q_one
from app.models.schemas import SessionCreate

router = APIRouter(prefix="/api/agent", tags=["agent"])

DEFAULT_TITLE = "新会话"
TITLE_MAX = 24


# --------------------------------------------------------------------------- #
# 基础工具（chat.py 复用）
# --------------------------------------------------------------------------- #
def _fmt(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


def _json_or_none(raw: Any) -> Any:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(str(raw))
    except Exception:  # noqa: BLE001
        return str(raw)


def get_session(session_id: str) -> dict[str, Any] | None:
    return q_one(
        "SELECT id, session_id, user_id, username, title, model, message_count, status,"
        " create_time, update_time FROM ai_session WHERE session_id = :sid",
        {"sid": session_id},
    )


def create_session_row(user_id: int, username: str | None, title: str | None = None) -> dict[str, Any]:
    session_id = uuid.uuid4().hex
    title = (title or "").strip() or DEFAULT_TITLE
    execute(
        "INSERT INTO ai_session (session_id, user_id, username, title, model, message_count, status)"
        " VALUES (:sid, :uid, :uname, :title, :model, 0, 1)",
        {
            "sid": session_id,
            "uid": user_id,
            "uname": username,
            "title": title[:200],
            "model": settings.llm_model,
        },
    )
    return {"session_id": session_id, "title": title, "user_id": user_id, "username": username}


def rename_session(session_id: str, title: str) -> None:
    execute(
        "UPDATE ai_session SET title = :title WHERE session_id = :sid",
        {"title": title[:200], "sid": session_id},
    )


def touch_session(session_id: str, message_delta: int = 0) -> None:
    execute(
        "UPDATE ai_session SET message_count = message_count + :delta, update_time = NOW()"
        " WHERE session_id = :sid",
        {"delta": message_delta, "sid": session_id},
    )


def add_message(session_id: str, user_id: int | None, role: str, content: str, status: int = 1) -> int:
    return execute(
        "INSERT INTO ai_message (session_id, user_id, role, content, status)"
        " VALUES (:sid, :uid, :role, :content, :status)",
        {"sid": session_id, "uid": user_id, "role": role, "content": content or "", "status": status},
    )


def finish_assistant_message(
    message_id: int,
    *,
    content: str,
    status: int,
    agents_used: int = 0,
    tool_calls: int = 0,
    duration_ms: int = 0,
    references_json: str | None = None,
) -> None:
    execute(
        "UPDATE ai_message SET content = :content, status = :status, agents_used = :au,"
        " tool_calls = :tc, duration_ms = :dur, references_json = :refs WHERE id = :id",
        {
            "content": content or "",
            "status": status,
            "au": int(agents_used),
            "tc": int(tool_calls),
            "dur": int(duration_ms),
            "refs": references_json,
            "id": message_id,
        },
    )


def touch_message_status(message_id: int, status: int) -> None:
    execute("UPDATE ai_message SET status = :status WHERE id = :id", {"status": status, "id": message_id})


def create_run(session_id: str, user_id: int | None, question: str) -> int:
    return execute(
        "INSERT INTO ai_run (session_id, user_id, question, status) VALUES (:sid, :uid, :q, 'running')",
        {"sid": session_id, "uid": user_id, "q": question},
    )


def finish_run(
    run_id: int,
    *,
    answer: str = "",
    status: str = "success",
    agents_used: int = 0,
    tool_calls: int = 0,
    duration_ms: int = 0,
    error_msg: str | None = None,
) -> None:
    execute(
        "UPDATE ai_run SET answer = :answer, status = :status, agents_used = :au,"
        " tool_calls = :tc, duration_ms = :dur, error_msg = :err WHERE id = :id",
        {
            "answer": answer or "",
            "status": status,
            "au": int(agents_used),
            "tc": int(tool_calls),
            "dur": int(duration_ms),
            "err": (error_msg or None),
            "id": run_id,
        },
    )


def load_history(session_id: str, before_message_id: int, limit: int = 12) -> list[dict[str, Any]]:
    rows = q_all(
        "SELECT id, role, content FROM ai_message"
        " WHERE session_id = :sid AND id < :mid AND status = 1 AND content <> ''"
        " ORDER BY id DESC LIMIT :lim",
        {"sid": session_id, "mid": before_message_id, "lim": limit},
    )
    return list(reversed(rows))


def list_steps(session_id: str, message_id: int | None = None) -> list[dict[str, Any]]:
    sql = (
        "SELECT id, step_no, step_type, agent_name, agent_label, tool_name, status, title,"
        " input_json, output_json, summary, duration_ms, create_time"
        " FROM ai_execution_step WHERE session_id = :sid"
    )
    params: dict[str, Any] = {"sid": session_id}
    if message_id is not None:
        sql += " AND message_id = :mid"
        params["mid"] = int(message_id)
    sql += " ORDER BY step_no, id"
    return q_all(sql, params)


# --------------------------------------------------------------------------- #
# 路由
# --------------------------------------------------------------------------- #
@router.get("/team")
def team() -> list[dict[str, Any]]:
    return get_team()


@router.get("/sessions")
def list_sessions(userId: int = Query(default=1)) -> list[dict[str, Any]]:
    rows = q_all(
        "SELECT session_id, username, title, message_count, status, create_time, update_time"
        " FROM ai_session WHERE user_id = :uid AND status = 1"
        " ORDER BY update_time DESC, id DESC LIMIT 100",
        {"uid": int(userId)},
    )
    return [
        {
            "sessionId": r["session_id"],
            "title": r["title"],
            "username": r["username"],
            "messageCount": int(r["message_count"] or 0),
            "status": int(r["status"]),
            "createTime": _fmt(r["create_time"]),
            "updateTime": _fmt(r["update_time"]),
        }
        for r in rows
    ]


@router.post("/sessions")
def create_session(payload: SessionCreate) -> dict[str, Any]:
    row = create_session_row(int(payload.userId), payload.username, payload.title)
    return {"sessionId": row["session_id"], "title": row["title"]}


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str, userId: int = Query(default=1)) -> dict[str, Any]:
    session = get_session(session_id)
    if not session or int(session["user_id"]) != int(userId):
        raise HTTPException(status_code=404, detail="会话不存在")
    execute(
        "UPDATE ai_session SET status = 0, update_time = NOW() WHERE session_id = :sid",
        {"sid": session_id},
    )
    return {"success": True, "sessionId": session_id}


@router.get("/sessions/{session_id}/messages")
def session_messages(session_id: str) -> list[dict[str, Any]]:
    if not get_session(session_id):
        raise HTTPException(status_code=404, detail="会话不存在")
    rows = q_all(
        "SELECT id, role, content, references_json, agents_used, tool_calls, duration_ms, status, create_time"
        " FROM ai_message WHERE session_id = :sid AND role IN ('user','assistant')"
        " ORDER BY id",
        {"sid": session_id},
    )
    return [
        {
            "id": int(r["id"]),
            "sessionId": session_id,
            "role": r["role"],
            "content": r["content"],
            "references": json.loads(r["references_json"])["items"] if r["references_json"] else [],
            "agentsUsed": int(r["agents_used"] or 0),
            "toolCalls": int(r["tool_calls"] or 0),
            "durationMs": int(r["duration_ms"] or 0),
            "status": int(r["status"]),
            "createTime": _fmt(r["create_time"]),
        }
        for r in rows
    ]


@router.get("/sessions/{session_id}/steps")
def session_steps(session_id: str, messageId: int | None = Query(default=None)) -> list[dict[str, Any]]:
    if not get_session(session_id):
        raise HTTPException(status_code=404, detail="会话不存在")
    rows = list_steps(session_id, messageId)
    return [
        {
            "id": int(r["id"]),
            "stepNo": int(r["step_no"]),
            "stepType": r["step_type"],
            "agentName": r["agent_name"],
            "agentLabel": r["agent_label"],
            "toolName": r["tool_name"],
            "status": r["status"],
            "title": r["title"],
            "input": _json_or_none(r["input_json"]),
            "output": _json_or_none(r["output_json"]),
            "summary": r["summary"],
            "durationMs": int(r["duration_ms"] or 0),
            "createTime": _fmt(r["create_time"]),
        }
        for r in rows
    ]
