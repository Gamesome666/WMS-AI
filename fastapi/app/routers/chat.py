"""对话接口：POST /api/agent/chat（SSE）。"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage

from app.agent import references as refs
from app.agent.supervisor import run_agent_chat
from app.agent.workers import Timeline
from app.models.schemas import ChatRequest
from app.routers import sessions as store

router = APIRouter(prefix="/api/agent", tags=["agent"])

SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def sse(event: str, data: dict[str, Any]) -> str:
    """单个 SSE 帧：event + 单行 JSON data。"""
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


@router.post("/chat")
async def chat(payload: ChatRequest, request: Request) -> StreamingResponse:
    return StreamingResponse(
        _event_stream(payload, request),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


async def _event_stream(payload: ChatRequest, request: Request) -> AsyncIterator[str]:
    started = time.perf_counter()
    question = (payload.question or "").strip()
    if not question:
        yield sse("error", {"message": "问题不能为空"})
        return

    session_id = ""
    title = ""
    user_message_id = 0
    assistant_id = 0
    run_id = 0
    try:
        session = store.get_session(payload.sessionId) if payload.sessionId else None
        if session is None:
            created = store.create_session_row(payload.userId, payload.username, question[:24])
            session_id = created["session_id"]
            title = created["title"]
        else:
            session_id = str(session["session_id"])
            title = str(session["title"] or "")
            if title in ("", store.DEFAULT_TITLE):
                title = question[:24]
                store.rename_session(session_id, title)

        user_message_id = store.add_message(session_id, payload.userId, "user", question, status=1)
        assistant_id = store.add_message(session_id, payload.userId, "assistant", "", status=2)
        run_id = store.create_run(session_id, payload.userId, question)
        store.touch_session(session_id, 2)
        history_rows = store.load_history(session_id, user_message_id, limit=10)
    except Exception as exc:  # noqa: BLE001
        yield sse("error", {"message": f"会话初始化失败：{exc}"})
        return

    yield sse(
        "start",
        {
            "sessionId": session_id,
            "userMessageId": user_message_id,
            "assistantMessageId": assistant_id,
            "runId": run_id,
            "title": title,
        },
    )

    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()

    async def emit(event: str, data: dict[str, Any]) -> None:
        await queue.put((event, data))

    timeline = Timeline(session_id, assistant_id, emit)
    # 引用收集器：在所有工具调用前激活，工具执行时把 _refs 提示 capture 进来
    collector = refs.ReferenceCollector()
    refs_token = refs.activate(collector)
    history: list[Any] = [
        HumanMessage(content=r["content"]) if r["role"] == "user" else AIMessage(content=r["content"])
        for r in history_rows
    ]

    async def runner() -> None:
        try:
            result = await run_agent_chat(
                session_id=session_id,
                message_id=assistant_id,
                question=question,
                history=history,
                timeline=timeline,
                username=payload.username,
                user_id=payload.userId,
            )
            await queue.put(("__done__", result))
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            await queue.put(("__error__", str(exc)))

    async def keepalive() -> None:
        try:
            while True:
                await asyncio.sleep(1.0)
                await queue.put(("__tick__", None))
        except asyncio.CancelledError:
            return

    task = asyncio.create_task(runner())
    ticker = asyncio.create_task(keepalive())
    completed = False

    try:
        while True:
            kind, data = await queue.get()

            if kind == "__tick__":
                if await request.is_disconnected():
                    completed = True
                    store.touch_message_status(assistant_id, 2)
                    store.finish_run(run_id, status="cancelled", duration_ms=int((time.perf_counter() - started) * 1000))
                    return
                continue

            if kind == "step":
                yield sse("step", data)
                continue

            if kind == "delta":
                yield sse("delta", data)
                continue

            if kind == "__done__":
                completed = True
                result = data or {}
                answer = str(result.get("answer") or "")
                agents_used = int(result.get("agentsUsed") or 0)
                tool_calls = int(result.get("toolCalls") or 0)
                duration_ms = int(result.get("durationMs") or (time.perf_counter() - started) * 1000)
                ref_items = collector.items()
                refs_json = collector.to_json() if ref_items else None
                store.finish_assistant_message(
                    assistant_id,
                    content=answer,
                    status=1,
                    agents_used=agents_used,
                    tool_calls=tool_calls,
                    duration_ms=duration_ms,
                    references_json=refs_json,
                )
                store.finish_run(
                    run_id,
                    answer=answer,
                    status="success",
                    agents_used=agents_used,
                    tool_calls=tool_calls,
                    duration_ms=duration_ms,
                )
                store.touch_session(session_id, 0)
                if ref_items:
                    yield sse("references", {"items": ref_items})
                yield sse(
                    "done",
                    {
                        "messageId": assistant_id,
                        "answer": answer,
                        "agentsUsed": agents_used,
                        "toolCalls": tool_calls,
                        "durationMs": duration_ms,
                        "references": ref_items,
                    },
                )
                return

            if kind == "__error__":
                completed = True
                message = f"生成回答失败：{data}"
                store.finish_assistant_message(assistant_id, content=message, status=0)
                store.finish_run(
                    run_id,
                    status="error",
                    duration_ms=int((time.perf_counter() - started) * 1000),
                    error_msg=str(data)[:500],
                )
                yield sse("error", {"message": message})
                return
    except asyncio.CancelledError:
        # 客户端断开：保留"进行中"状态，交由后台收尾
        store.touch_message_status(assistant_id, 2)
        store.finish_run(run_id, status="cancelled", duration_ms=int((time.perf_counter() - started) * 1000))
        raise
    finally:
        ticker.cancel()
        if not task.done():
            task.cancel()
        try:
            refs.deactivate(refs_token)
        except Exception:  # noqa: BLE001
            pass
        if not completed and assistant_id:
            store.touch_message_status(assistant_id, 2)
            store.finish_run(run_id, status="cancelled", duration_ms=int((time.perf_counter() - started) * 1000))
