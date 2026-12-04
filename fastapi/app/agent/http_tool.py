"""L2-b · HTTP 工具：让管理员把外部系统接口注册成 Agent 能调用的工具。

一份 `sys_http_tool` 行 = 一个 LLM 可见的工具：

    {method} {url_template}      ← {keyword} 这类占位符 = LLM 要填的参数
    headers / query / body        ← 同样支持占位符，token 就写在这里
    response_path                 ← 只把 data.list 这类子结构回传给模型
    max_chars                     ← 回传字符上限，超了截断并标注

安全边界（默认收紧，收紧的原因是这些工具直接出网）
  1. 只允许 http/https，不跟随跳转（避免被 302 带去别的主机）。
  2. 私网 / 环回 / link-local 默认拒绝，防 SSRF；要接自家内网 API 必须显式开
     `allow_private` 或把主机写进 `sys_ai_setting.http_tool_allow_hosts`。
  3. 白名单一旦非空即进入「只允许清单内主机」模式（支持 `.corp.local` 后缀）。
  4. 强制超时 + 响应字符上限；错误只回一句可读原因，不把异常栈给模型。
  5. 每次调用写 `sys_http_tool_log`，企业交付时能回答「这条结论来自哪个外部系统」。

缓存 3 秒（与动态 Agent 同节奏）：发布后最迟 3 秒生效。
"""

from __future__ import annotations

import ipaddress
import json
import socket
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import httpx
from langchain_core.tools import BaseTool, StructuredTool
from pydantic import Field, create_model
from sqlalchemy import text

from app.core.db import dumps, q_all, q_one, tx
from app.core.runtime_config import current as runtime

CACHE_TTL = 3.0
_GROUP = "http"
_ALLOWED_SCHEMES = ("http", "https")


# --------------------------------------------------------------------------- #
# 数据模型
# --------------------------------------------------------------------------- #
@dataclass
class HttpTool:
    id: int
    name: str
    label: str
    description: str
    method: str
    url_template: str
    headers: dict[str, str] = field(default_factory=dict)
    query: dict[str, str] = field(default_factory=dict)
    body: str = ""
    hints: dict[str, str] = field(default_factory=dict)
    response_path: str = ""
    timeout_ms: int = 8000
    max_chars: int = 4000
    read_only: bool = True
    allow_private: bool = False
    status: str = "published"

    @property
    def params(self) -> list[str]:
        """从模板里推导参数名（保序去重）。"""
        import re

        names: list[str] = []
        for chunk in (self.url_template, self.body, dumps(self.query), dumps(self.headers)):
            for m in re.finditer(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", chunk or ""):
                n = m.group(1)
                if n not in names:
                    names.append(n)
        return names


# --------------------------------------------------------------------------- #
# 缓存
# --------------------------------------------------------------------------- #
_cache: dict[str, HttpTool] = {}
_cache_at = 0.0


def invalidate() -> None:
    global _cache_at
    _cache_at = 0.0


def _row_to_tool(r: dict[str, Any]) -> HttpTool:
    def _json(v: Any) -> dict[str, Any]:
        if not v:
            return {}
        try:
            out = json.loads(v)
            return out if isinstance(out, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    return HttpTool(
        id=int(r["id"]),
        name=str(r["tool_name"]),
        label=str(r.get("label") or r["tool_name"]),
        description=str(r.get("description") or "").strip() or f"调用外部接口 {r['tool_name']}",
        method=str(r.get("method") or "GET").upper(),
        url_template=str(r.get("url_template") or ""),
        headers={str(k): str(v) for k, v in _json(r.get("headers_json")).items()},
        query={str(k): str(v) for k, v in _json(r.get("query_json")).items()},
        body=str(r.get("body_template") or ""),
        hints={str(k): str(v) for k, v in _json(r.get("param_hints")).items()},
        response_path=str(r.get("response_path") or ""),
        timeout_ms=int(r.get("timeout_ms") or 8000),
        max_chars=int(r.get("max_chars") or 4000),
        read_only=bool(int(r.get("read_only") or 0)),
        allow_private=bool(int(r.get("allow_private") or 0)),
        status=str(r.get("status") or "published"),
    )


_SELECT = (
    "SELECT id, tool_name, label, description, method, url_template, headers_json, query_json,"
    " body_template, param_hints, response_path, timeout_ms, max_chars, read_only,"
    " allow_private, status FROM sys_http_tool"
)


def load(force: bool = False) -> dict[str, HttpTool]:
    """已启用的 HTTP 工具；总开关关掉或表不存在时返回空。"""
    global _cache, _cache_at
    now = time.time()
    if not force and _cache_at and now - _cache_at < CACHE_TTL:
        return _cache

    out: dict[str, HttpTool] = {}
    try:
        if runtime().flag("http_tool_enabled", True):
            for r in q_all(
                _SELECT + " WHERE status = 'published' AND enabled = 1 ORDER BY id", {}
            ):
                t = _row_to_tool(r)
                if t.url_template:
                    out[t.name] = t
    except Exception as exc:  # noqa: BLE001 - 表未建/DB 抖动都不该阻断对话
        print(f"[http_tool] load failed: {exc}")
        out = {}

    _cache = out
    _cache_at = now
    return out


def get(tool_id: int) -> HttpTool | None:
    row = q_one(_SELECT + " WHERE id = :i", {"i": int(tool_id)})
    return _row_to_tool(row) if row else None


# --------------------------------------------------------------------------- #
# 安全校验：scheme / 主机白名单 / 私网
# --------------------------------------------------------------------------- #
class HttpToolError(RuntimeError):
    """可直接回给模型的、可读的调用失败原因。"""


def _is_private_host(host: str) -> bool:
    if not host:
        return True
    if host in ("localhost", "localhost.localdomain"):
        return True
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception:  # noqa: BLE001 - 解析失败按私网处理，宁可拒绝
        return True
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            return True
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return True
    return False


def _host_allowed(host: str, whitelist: list[str]) -> bool:
    host = (host or "").lower()
    for item in whitelist:
        item = item.strip().lower()
        if not item:
            continue
        if item.startswith("."):
            if host == item[1:] or host.endswith(item):
                return True
        elif host == item or (item.startswith("*.") and host.endswith(item[1:])):
            return True
    return False


def _guard(spec: HttpTool, url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in _ALLOWED_SCHEMES:
        raise HttpToolError(f"只支持 http/https，收到 {parsed.scheme or '空'}")
    host = (parsed.hostname or "").lower()
    if not host:
        raise HttpToolError("URL 里没有主机名")

    whitelist = [s for s in str(runtime().get("http_tool_allow_hosts", "") or "").split(",")]
    whitelist = [w.strip() for w in whitelist if w.strip()]
    allow_private = spec.allow_private or runtime().flag("http_tool_allow_private", False)

    if whitelist:
        if not _host_allowed(host, whitelist):
            raise HttpToolError(
                f"主机 {host} 不在白名单内（当前只允许：{', '.join(whitelist[:5])}）"
            )
        return
    if not allow_private and _is_private_host(host):
        raise HttpToolError(
            f"主机 {host} 属于私网/环回地址，已被拦截；确需访问请在该工具上打开「允许私网」"
        )


# --------------------------------------------------------------------------- #
# 模板填充 + 请求
# --------------------------------------------------------------------------- #
def _fill(template: str, args: dict[str, Any]) -> str:
    out = template or ""

    def repl(m):
        key = m.group(1)
        if key not in args:
            raise HttpToolError(f"缺少参数 {key}")
        return str(args[key])

    import re

    return re.sub(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", repl, out)


def _pick(data: Any, path: str) -> Any:
    cur = data
    for part in [p for p in (path or "").split(".") if p]:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
    return cur


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f'…（已截断，原长 {len(text)} 字符）'


def _log(
    spec: HttpTool,
    url: str,
    status_code: int,
    ok: bool,
    duration_ms: int,
    resp_chars: int,
    error: str = "",
    agent_key: str = "",
) -> None:
    """审计：失败也不抛，不能因为日志写不进去影响对话。"""
    try:
        with tx() as conn:
            conn.execute(
                text(
                    "INSERT INTO sys_http_tool_log"
                    " (tool_name, agent_key, url, method, status_code, ok, duration_ms,"
                    "  resp_chars, error) VALUES (:t, :a, :u, :m, :s, :ok, :d, :rc, :e)"
                ),
                {
                    "t": spec.name,
                    "a": agent_key,
                    "u": url[:1000],
                    "m": spec.method,
                    "s": int(status_code),
                    "ok": 1 if ok else 0,
                    "d": int(duration_ms),
                    "rc": int(resp_chars),
                    "e": (error or "")[:500],
                },
            )
            # 只留最近 2000 条，避免表无限膨胀
            if int(time.time()) % 20 == 0:
                conn.execute(
                    text(
                        "DELETE FROM sys_http_tool_log WHERE id < "
                        "(SELECT * FROM (SELECT MAX(id) - 2000 FROM sys_http_tool_log) x)"
                    )
                )
    except Exception:  # noqa: BLE001
        pass


def call(spec: HttpTool, args: dict[str, Any] | None = None, agent_key: str = "") -> dict[str, Any]:
    """真正发一次请求，返回给模型的紧凑 JSON（dict）。"""
    args = {k: v for k, v in (args or {}).items() if v is not None}
    # 缺参时给空串，别因为模型漏填就整次失败
    for p in spec.params:
        args.setdefault(p, "")

    url = _fill(spec.url_template, args)
    _guard(spec, url)

    headers = {k: _fill(v, args) for k, v in spec.headers.items()}
    params = {k: _fill(v, args) for k, v in spec.query.items()}
    body = _fill(spec.body, args) if spec.body else None
    timeout = max(1, min(int(spec.timeout_ms or 8000), 60000)) / 1000.0

    started = time.time()
    status_code = 0
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            # 坑：httpx 收到 params={} 会把 URL 上已有的查询串整个吃掉（url.copy_merge_params），
            # 所以空值必须传 None，否则模板里的 ?sku={sku} 全部丢失。
            resp = client.request(
                spec.method,
                url,
                headers=headers or None,
                params=params or None,
                content=body,
            )
        status_code = resp.status_code
        duration_ms = int((time.time() - started) * 1000)
        raw = resp.text or ""
        if status_code >= 400:
            _log(spec, url, status_code, False, duration_ms, len(raw), f"HTTP {status_code}", agent_key)
            return {
                "ok": False,
                "status": status_code,
                "durationMs": duration_ms,
                "error": f"外部接口返回 {status_code}",
                "body": _clip(raw, min(spec.max_chars, 800)),
            }
        try:
            data: Any = resp.json()
        except Exception:  # noqa: BLE001 - 非 JSON 就原样回传
            _log(spec, url, status_code, True, duration_ms, len(raw), "", agent_key)
            return {
                "ok": True,
                "status": status_code,
                "durationMs": duration_ms,
                "text": _clip(raw, spec.max_chars),
            }

        if spec.response_path:
            picked = _pick(data, spec.response_path)
            if picked is None:
                payload = {
                    "ok": False,
                    "status": status_code,
                    "error": f"响应里没有 {spec.response_path}",
                    "preview": _clip(dumps(data), 400),
                }
                _log(spec, url, status_code, False, duration_ms, len(dumps(data)), "path miss", agent_key)
                return payload
            data = picked

        text_out = dumps(data)
        payload = {
            "ok": True,
            "status": status_code,
            "durationMs": duration_ms,
            "data": data if len(text_out) <= spec.max_chars else _clip(text_out, spec.max_chars),
        }
        _log(spec, url, status_code, True, duration_ms, len(text_out), "", agent_key)
        return payload
    except HttpToolError as exc:
        _log(spec, url, status_code, False, 0, 0, str(exc), agent_key)
        return {"ok": False, "status": 0, "error": str(exc)}
    except httpx.TimeoutException:
        duration_ms = int((time.time() - started) * 1000)
        _log(spec, url, 0, False, duration_ms, 0, "timeout", agent_key)
        return {"ok": False, "status": 0, "error": f"外部接口超时（>{timeout:.1f}s）"}
    except Exception as exc:  # noqa: BLE001
        duration_ms = int((time.time() - started) * 1000)
        _log(spec, url, 0, False, duration_ms, 0, str(exc), agent_key)
        return {"ok": False, "status": 0, "error": f"调用失败：{type(exc).__name__}: {exc}"[:300]}


# --------------------------------------------------------------------------- #
# 变成 LangChain 工具
# --------------------------------------------------------------------------- #
def _args_model(spec: HttpTool):
    """按模板占位符生成参数模型；全部可选，缺参给空串。"""
    fields: dict[str, Any] = {}
    for p in spec.params:
        hint = spec.hints.get(p) or f"{p} 参数"
        fields[p] = (str, Field(default="", description=hint))
    cls_name = "".join(part.capitalize() for part in spec.name.split("_")) + "Args"
    if not fields:
        return create_model(cls_name)
    return create_model(cls_name, **fields)


def build_tool(spec: HttpTool, agent_key: str = "") -> BaseTool:
    def _run(**kwargs: Any) -> str:
        out = call(spec, kwargs, agent_key=agent_key)
        return dumps(out)

    return StructuredTool.from_function(
        func=_run,
        name=spec.name,
        description=spec.description[:1200],
        args_schema=_args_model(spec),
    )


def build_tools(specs: dict[str, HttpTool], agent_key: str = "") -> list[BaseTool]:
    return [build_tool(s, agent_key=agent_key) for s in specs.values()]


# --------------------------------------------------------------------------- #
# 工具目录同步（进 sys_tool，复用 L2-a 的勾选 UI）
# --------------------------------------------------------------------------- #
def to_sys_tool_rows() -> list[dict[str, Any]]:
    import json as _json

    rows: list[dict[str, Any]] = []
    for r in q_all(_SELECT + " ORDER BY id", {}):
        t = _row_to_tool(r)
        schema = _args_model(t).model_json_schema()
        rows.append(
            {
                "tool_name": t.name,
                "label": t.label,
                "description": t.description[:2000],
                "args_schema": _json.dumps(schema, ensure_ascii=False),
                "impl_type": "http",
                "impl_ref": t.name,
                "write_access": 0 if t.read_only else 1,
                "group_name": _GROUP,
            }
        )
    return rows


def seed_tools() -> int:
    """把 sys_http_tool 同步进 sys_tool；并清掉已删除的 http 工具目录项。"""
    rows = to_sys_tool_rows()
    sql = (
        "INSERT INTO sys_tool"
        " (tool_name, label, description, args_schema, impl_type, impl_ref, write_access,"
        "  group_name, enabled) VALUES (:tool_name, :label, :description, :args_schema,"
        "  :impl_type, :impl_ref, :write_access, :group_name, 1)"
        " ON DUPLICATE KEY UPDATE label=VALUES(label), description=VALUES(description),"
        "  args_schema=VALUES(args_schema), impl_type='http', write_access=VALUES(write_access),"
        "  group_name=VALUES(group_name)"
    )
    with tx() as conn:
        for r in rows:
            conn.execute(text(sql), r)
        if rows:
            names = [r["tool_name"] for r in rows]
            placeholders = ", ".join(f":n{i}" for i in range(len(names)))
            conn.execute(
                text(
                    "DELETE FROM sys_tool WHERE impl_type = 'http' "
                    f"AND tool_name NOT IN ({placeholders})"
                ),
                {f"n{i}": n for i, n in enumerate(names)},
            )
        else:
            conn.execute(text("DELETE FROM sys_tool WHERE impl_type = 'http'"))
    invalidate()
    return len(rows)
