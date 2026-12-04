"""数据库访问层：SQLAlchemy Core + text() 原生 SQL，不建 ORM 模型。

只读：wms_* / sys_* ；
读写：ai_session / ai_message / ai_execution_step / ai_run ；
业务写入仅限 AI 草稿单（wms_inbound_order(+detail) / wms_outbound_order(+detail)）。
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Iterator, Sequence

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

from app.core.config import settings

engine = create_engine(
    settings.db_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    pool_size=5,
    max_overflow=10,
    future=True,
)


# --------------------------------------------------------------------------- #
# 查询封装
# --------------------------------------------------------------------------- #
def q_all(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        return [dict(row._mapping) for row in result]


def q_one(sql: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    with engine.connect() as conn:
        row = conn.execute(text(sql), params or {}).first()
        return dict(row._mapping) if row is not None else None


def q_val(sql: str, params: dict[str, Any] | None = None) -> Any:
    with engine.connect() as conn:
        return conn.execute(text(sql), params or {}).scalar()


def execute(sql: str, params: dict[str, Any] | None = None) -> int:
    """执行写语句并返回 lastrowid（无则返回 rowcount）。"""
    with engine.begin() as conn:
        result = conn.execute(text(sql), params or {})
        return int(result.lastrowid or result.rowcount or 0)


@contextmanager
def tx() -> Iterator[Connection]:
    """事务上下文：异常自动回滚。"""
    with engine.begin() as conn:
        yield conn


def ping() -> bool:
    try:
        return q_val("SELECT 1") == 1
    except Exception:  # pragma: no cover - 健康检查兜底
        return False


def q_page(sql: str, params: dict[str, Any] | None, limit: int) -> tuple[list[dict[str, Any]], bool]:
    """按 limit 取数并返回 (行, 是否被截断)。SQL 中用 :lim 作为条数占位符。"""
    limit = max(1, int(limit))
    merged = dict(params or {})
    merged["lim"] = limit + 1
    rows = q_all(sql, merged)
    return rows[:limit], len(rows) > limit


# --------------------------------------------------------------------------- #
# JSON 序列化（工具返回值固定为紧凑 JSON 字符串）
# --------------------------------------------------------------------------- #
def _default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        f = float(obj)
        return int(f) if f.is_integer() else round(f, 4)
    if isinstance(obj, datetime):
        return obj.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(obj, date):
        return obj.strftime("%Y-%m-%d")
    if isinstance(obj, time):
        return obj.strftime("%H:%M:%S")
    if isinstance(obj, (bytes, bytearray)):
        return obj.decode("utf-8", "replace")
    return str(obj)


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=_default)


MAX_JSON_CHARS = 6000


def json_text(payload: Any, max_chars: int = MAX_JSON_CHARS) -> str:
    """紧凑 JSON 字符串，过长时按 items 逐级裁剪并标记 truncated。

    目标：任何时候都不把整库结果塞进模型上下文。
    """
    data = payload
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        items: Sequence[Any] = data["items"]
        if not items:
            # 空结果不是"被截断"，别给模型错误暗示
            text_out = dumps(dict(data))
            if len(text_out) <= max_chars:
                return text_out
        keep = len(items)
        while keep > 0:
            candidate = dict(data)
            candidate["items"] = list(items[:keep])
            if keep < len(items):
                candidate["truncated"] = True
                candidate["note"] = f"结果过大，仅返回前 {keep} 条"
            text_out = dumps(candidate)
            if len(text_out) <= max_chars:
                return text_out
            keep = keep // 2
        candidate = dict(data)
        candidate["items"] = []
        candidate["truncated"] = True
        candidate["note"] = "结果过大，已全部截断，请缩小查询范围"
        return dumps(candidate)

    text_out = dumps(data)
    if len(text_out) <= max_chars:
        return text_out
    return dumps(
        {
            "truncated": True,
            "note": "结果过大已截断，请缩小查询范围后重试",
            "preview": text_out[: max_chars // 2],
        }
    )
