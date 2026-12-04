"""子 Agent 执行器：多轮「LLM → 工具 → LLM」循环 + SSE 步骤时间线。"""

from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass, field
from itertools import count
from typing import Any, Awaitable, Callable

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from app.agent.prompts import worker_prompt
from app.agent.registry import agent_label
from app.core.config import settings
from app.core.db import dumps, execute, json_text
from app.agent import references as refs
from app.core import runtime_config
from app.core.llm import get_llm

EmitFn = Callable[[str, dict[str, Any]], Awaitable[None]]

# 压制专家生成时延：低温度 + 限制输出长度
WORKER_TEMPERATURE = 0.1
WORKER_MAX_TOKENS = 450


# --------------------------------------------------------------------------- #
# 步骤时间线：同一 stepNo 先 running 后 success，落库 ai_execution_step
# --------------------------------------------------------------------------- #
def _clip(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text[:limit]


def _safe(obj: Any) -> Any:
    """确保可 JSON 序列化（工具入参可能含 Decimal / 模型私有类型）。"""
    try:
        return json.loads(dumps(obj))
    except Exception:  # noqa: BLE001
        return str(obj)


class StepHandle:
    __slots__ = ("step_no", "step_id", "step_type", "agent_name", "agent_label", "tool_name", "title", "input")

    def __init__(
        self,
        step_no: int,
        step_id: int,
        step_type: str,
        agent_name: str | None,
        agent_label_: str | None,
        tool_name: str | None,
        title: str | None,
        input_: Any,
    ) -> None:
        self.step_no = step_no
        self.step_id = step_id
        self.step_type = step_type
        self.agent_name = agent_name
        self.agent_label = agent_label_
        self.tool_name = tool_name
        self.title = title
        self.input = input_


class Timeline:
    """负责发 step 帧 + 落库。

    stepNo 用 itertools.count 发号（CPython 里 next() 原子），并发专家同时 begin 也不会重号；
    DB 写入走 asyncio.to_thread，避免并发时阻塞事件循环。
    """

    def __init__(self, session_id: str, message_id: int, emit: EmitFn) -> None:
        self.session_id = session_id
        self.message_id = message_id
        self._emit = emit
        self._counter = count(1)
        self._last_no = 0
        self._t0 = time.perf_counter()

    @property
    def step_count(self) -> int:
        return self._last_no

    def elapsed_ms(self) -> int:
        return int((time.perf_counter() - self._t0) * 1000)

    async def begin(
        self,
        step_type: str,
        *,
        agent_name: str | None = None,
        agent_label_value: str | None = None,
        tool_name: str | None = None,
        title: str | None = None,
        input_: Any = None,
    ) -> StepHandle:
        step_no = next(self._counter)  # 并发安全：不跨 await，next() 原子
        self._last_no = step_no
        input_clean = None if input_ is None else _safe(input_)
        params = {
            "sid": self.session_id,
            "mid": self.message_id,
            "no": step_no,
            "stype": _clip(step_type, 24),
            "an": _clip(agent_name, 64),
            "al": _clip(agent_label_value, 64),
            "tn": _clip(tool_name, 64),
            "title": _clip(title, 255),
            "inp": None if input_clean is None else dumps(input_clean),
        }
        step_id = 0
        try:
            step_id = await asyncio.to_thread(_insert_step, params)
        except Exception as exc:  # noqa: BLE001 - 落库失败不阻断对话
            print(f"[timeline] insert step failed: {exc}")

        frame = {
            "stepNo": step_no,
            "stepType": step_type,
            "agentName": agent_name,
            "agentLabel": agent_label_value,
            "toolName": tool_name,
            "status": "running",
            "title": title,
            "input": input_clean,
            "summary": None,
            "durationMs": 0,
        }
        await self._emit("step", frame)
        return StepHandle(
            step_no, step_id, step_type, agent_name, agent_label_value, tool_name, title, input_clean
        )

    async def finish(
        self,
        handle: StepHandle,
        *,
        step_type: str | None = None,
        status: str = "success",
        summary: str | None = None,
        output: Any = None,
        duration_ms: int = 0,
    ) -> None:
        new_type = step_type or handle.step_type
        summary = _clip(summary, 500)
        out_clean = None if output is None else _safe(output)
        params = {
            "stype": _clip(new_type, 24),
            "status": _clip(status, 16),
            "summary": summary,
            "out": None if out_clean is None else dumps(out_clean),
            "dur": int(duration_ms),
            "id": handle.step_id,
        }
        try:
            await asyncio.to_thread(_update_step, params)
        except Exception as exc:  # noqa: BLE001
            print(f"[timeline] update step failed: {exc}")

        frame = {
            "stepNo": handle.step_no,
            "stepType": new_type,
            "agentName": handle.agent_name,
            "agentLabel": handle.agent_label,
            "toolName": handle.tool_name,
            "status": status,
            "title": handle.title,
            "input": handle.input,
            "summary": summary,
            "durationMs": int(duration_ms),
        }
        await self._emit("step", frame)


_INSERT_STEP_SQL = """
INSERT INTO ai_execution_step
  (session_id, message_id, step_no, step_type, agent_name, agent_label,
   tool_name, status, title, input_json, duration_ms)
VALUES (:sid, :mid, :no, :stype, :an, :al, :tn, 'running', :title, :inp, 0)
"""

_UPDATE_STEP_SQL = """
UPDATE ai_execution_step
   SET step_type = :stype, status = :status, summary = :summary,
       output_json = :out, duration_ms = :dur
 WHERE id = :id
"""


def _insert_step(params: dict[str, Any]) -> int:
    return execute(_INSERT_STEP_SQL, params)


def _update_step(params: dict[str, Any]) -> int:
    return execute(_UPDATE_STEP_SQL, params)


# --------------------------------------------------------------------------- #
# 工具调用摘要
# --------------------------------------------------------------------------- #
def summarize_tool_result(tool_name: str, result: Any) -> str:
    text = str(result)
    try:
        data = json.loads(text)
    except Exception:  # noqa: BLE001
        return f"{tool_name} 返回 {len(text)} 字符"
    if not isinstance(data, dict):
        return f"{tool_name} 返回 {len(text)} 字符"
    if data.get("ok") is False:
        return _clip(data.get("message") or "执行失败", 200) or "执行失败"
    if data.get("ok") is True:
        order_no = data.get("orderNo")
        return f"创建成功：{order_no}" if order_no else "创建成功"
    items = data.get("items")
    if isinstance(items, list):
        suffix = "（已截断）" if data.get("truncated") else ""
        return f"返回 {len(items)} 条{suffix}"
    for key in ("sumInboundQty", "sumQuantity", "count", "itemCount", "dim", "kind"):
        if key in data:
            return f"{key}={data[key]}"
    return f"返回 {len(text)} 字符"


def message_text(message: Any) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if isinstance(item.get("text"), str):
                    parts.append(item["text"])
        return "".join(parts)
    return str(content or "")


# 模型偶尔把工具调用写成 DSML/XML 文本（ASCII 竖线 | 和全角 ｜ 都见过），不能漏给用户
_DSML_RE = re.compile(r"<[^<>]*?DSML[\s\S]*?(?:</[^<>]*?DSML[^<>]*?calls\s*>|$)", re.I)
_TAG_LEFTOVER = re.compile(r"</?[^<>]{0,80}DSML[^<>]{0,80}>", re.I)
_ANY_DSML = re.compile(r"DSML", re.I)


def strip_tool_markup(text: str) -> str:
    """剥掉模型误输出的工具调用标记；剥完为空说明整段都是标记。"""
    if not text:
        return ""
    cleaned = _DSML_RE.sub("", text)
    cleaned = _TAG_LEFTOVER.sub("", cleaned)
    cleaned = re.sub(r"<[^<>]*?DSML[\s\S]*", "", cleaned, flags=re.I)
    if _ANY_DSML.search(cleaned):  # 还有残留标记碎片 → 整段作废，交给上层重答
        cleaned = ""
    return cleaned.strip()


@dataclass
class WorkerResult:
    agent_key: str
    label: str
    content: str
    tool_calls: int = 0
    tools_used: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# 单个专家执行
# --------------------------------------------------------------------------- #
async def run_worker(
    agent_key: str,
    task: str,
    timeline: Timeline,
    tools: list[BaseTool],
    *,
    label_override: str | None = None,
    prompt_override: str | None = None,
    model_override: str | None = None,
) -> WorkerResult:
    # 动态 Agent（sys_agent_def）走 override：标签/提示词/模型都在 DB 里，代码里没有登记
    label = label_override or agent_label(agent_key)
    tool_map: dict[str, BaseTool] = {t.name: t for t in tools}
    # 管理员的「AI 设置 → Agent 编排」可覆盖 prompt / 模型 / 温度 / 工具轮次
    agent_cfg = runtime_config.current().agent(agent_key)
    system_text = prompt_override or agent_cfg.prompt_override or worker_prompt(agent_key)
    llm = get_llm(
        temperature=WORKER_TEMPERATURE if agent_cfg.temperature is None else agent_cfg.temperature,
        max_tokens=WORKER_MAX_TOKENS,
        agent_key=agent_key,
        model=model_override or None,
    ).bind_tools(tools)
    messages: list[Any] = [
        SystemMessage(content=system_text),
        HumanMessage(content=task),
    ]
    calls_done = 0
    nudged = 0
    tools_used: list[str] = []

    for _round in range(max(1, agent_cfg.max_rounds or settings.max_tool_rounds)):
        ai: AIMessage = await llm.ainvoke(messages)
        calls = getattr(ai, "tool_calls", None) or []
        if not calls:
            # 兜底：第一轮既没调工具也没给文本 = 模型偷懒，强迫它去查数（只重试一次）
            _text = message_text(ai).strip()
            _clean = strip_tool_markup(_text)
            # 模型把工具调用写成了 XML/DSML 文本：纠正一次，别把标记漏给用户
            if _text and not _clean and nudged < 1:
                nudged += 1
                allowed = "、".join(sorted(tool_map)) or "无"
                messages.append(
                    HumanMessage(
                        content=(
                            f"不要输出 XML / DSML 工具调用标记。你只能使用这些工具：{allowed}；"
                            "工具已经返回过数据，请直接用中文写结论（先结论，再关键数字，最后建议），"
                            "不要再输出任何尖括号标记，也不要调用清单外的工具。"
                        )
                    )
                )
                continue
            if calls_done == 0 and _round == 0 and not _clean:
                messages.append(
                    HumanMessage(
                        content=(
                            "你必须先调用工具获取真实数据，不允许空回答。"
                            "缺少商品 / 库位 / 供应商的 ID 时，先用检索类工具（如 query_stock、query_inbound_orders）"
                            "查到 id 与编码，再调用写类工具。"
                        )
                    )
                )
                continue
            return WorkerResult(
                agent_key=agent_key,
                label=label,
                content=_clean or "（专家未返回内容）",
                tool_calls=calls_done,
                tools_used=tools_used,
            )
        messages.append(ai)
        for call in calls:
            name = call.get("name") or "unknown"
            args = call.get("args") or {}
            handle = await timeline.begin(
                "tool_start",
                agent_name=agent_key,
                agent_label_value=label,
                tool_name=name,
                title=f"{label} · 调用 {name}",
                input_=args,
            )
            started = time.perf_counter()
            status = "success"
            try:
                tool = tool_map.get(name)
                if tool is None:
                    raise ValueError(f"未注册的工具 {name}")
                # 工具内部是同步 SQLAlchemy 查询，放线程池执行，避免并发时阻塞事件循环
                result = await asyncio.to_thread(tool.invoke, args)
                # 收集工具返回里的 _refs 提示（ContextVar 在 to_thread 中可见）
                try:
                    refs.capture(result)
                except Exception as _exc:  # noqa: BLE001
                    print(f'[refs] capture failed: {_exc!r}')
            except Exception as exc:  # noqa: BLE001
                status = "error"
                result = json_text({"ok": False, "message": f"工具执行失败：{exc}"})
            duration = int((time.perf_counter() - started) * 1000)
            calls_done += 1
            if name not in tools_used:
                tools_used.append(name)
            await timeline.finish(
                handle,
                step_type="tool_end",
                status=status,
                summary=summarize_tool_result(name, result),
                output=result,
                duration_ms=duration,
            )
            messages.append(
                ToolMessage(
                    content=str(result),
                    tool_call_id=call.get("id") or f"call_{calls_done}",
                )
            )

    # 轮次用尽：不带工具再问一次，强制产出文本结论
    ai = await get_llm(temperature=WORKER_TEMPERATURE, max_tokens=WORKER_MAX_TOKENS).ainvoke(messages)
    final_text = strip_tool_markup(message_text(ai))
    if not final_text:
        # 模型又输出了工具标记：明确告知「工具已全部执行完，只需总结」，再来一次
        messages.append(
            HumanMessage(
                content=(
                    "不要输出任何 XML / DSML 标记，也不要再调用工具（本轮工具已执行完毕）。"
                    "请只用中文写结论：先结论一句话，再列出关键数字，最后给一条建议，200 字以内。"
                )
            )
        )
        ai = await get_llm(temperature=WORKER_TEMPERATURE, max_tokens=WORKER_MAX_TOKENS).ainvoke(messages)
        final_text = strip_tool_markup(message_text(ai))
    if not final_text:
        used = "、".join(tools_used) if tools_used else "无"
        final_text = f"已查询数据（调用：{used}），但模型未能生成结论，请再问一次或换个说法。"
    return WorkerResult(
        agent_key=agent_key,
        label=label,
        content=final_text,
        tool_calls=calls_done,
        tools_used=tools_used,
    )
