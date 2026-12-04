# -*- coding: utf-8 -*-
"""
mini_agent.py —— 200 行讲完 AI 助手的内核
============================================

这个文件是 `fastapi/app/agent/` 的**浓缩版**：
砍掉数据库、砍掉 LangChain/LangGraph、砍掉 SSE/前端，
只留下不可再少的骨架，让你能一眼看穿：

    LLM → 决定调工具 → 真的去调 → 结果塞回上下文 → 再问 LLM → 直到它说"我说完了"

对照关系（左边是玩具，右边是项目真身）：

    ┌──────────────────────────┬──────────────────────────────────────┐
    │ mini_agent.py            │ fastapi/app/agent/                   │
    ├──────────────────────────┼──────────────────────────────────────┤
    │ chat()                   │ core/llm.py · get_llm()              │
    │ TOOLS / call_tool()      │ tools_stock.py · @tool               │
    │ run_agent_loop()         │ workers.py · run_worker()   ★核心    │
    │ SUPERVISOR_TOOLS         │ supervisor.py · 专家即工具   ★支点  │
    │ ask()                    │ supervisor.py · run_agent_chat()     │
    │ stream_answer()          │ supervisor.py · _stream_answer()     │
    └──────────────────────────┴──────────────────────────────────────┘

运行（零第三方依赖，只要 Python 3.11+）：

    python learning/mini_agent.py

想改端点/模型，看下面 CONFIG 段。
"""

from __future__ import annotations

import http.client
import json
import time
import urllib.error
import urllib.request
from typing import Any, Callable

# =========================================================================== #
# 第 0 部分 · 配置
# =========================================================================== #

CONFIG = {
    "base_url": "https://opencode.ai/inference/go/openai/v1",
    # 换成你自己的 key；教学代码不内置真实密钥
    "api_key": "oc_sk_xxxxxxxxxxxxxxxxxxxxxxxx",
    "model": "deepseek-v4.1-flash",
    # 这个网关强制要求，值任意非空；漏了直接 400 MissingSessionID
    "session_header": "mini-agent-demo",
    "timeout": 60,
}

# 空 ProxyHandler = 不走任何代理，直连。见下方 _open() 里的注释。
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# =========================================================================== #
# 第 1 部分 · 最底层：调一次 LLM
# =========================================================================== #

def chat(
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    stream: bool = False,
    temperature: float = 0.2,
    max_tokens: int | None = None,
) -> Any:
    """调一次 Chat Completions。

    三种模式：
      1. tools=None, stream=False  → 拿到完整 AIMessage（dict）
      2. tools=[...]               → 模型可能返回 tool_calls，让你去执行
      3. stream=True               → 返回生成器，边生成边吐文字

    这就是整个"AI 助手"与外界唯一的通信接口。剩下的全是编排。
    """
    body: dict[str, Any] = {
        "model": CONFIG["model"],
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        body["tools"] = tools
    if max_tokens:
        body["max_tokens"] = max_tokens
    if stream:
        body["stream"] = True

    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream" if stream else "application/json",
        "Authorization": f"Bearer {CONFIG['api_key']}",
        # ★ 这个网关必须带，漏了就是 400 MissingSessionID
        "x-opencode-session": CONFIG["session_header"],
        # ★ 网关套了 Cloudflare，默认的 "Python-urllib/3.x" UA 会被直接 403。
        #   浏览器/curl/httpx 的 UA 都能过，随便挑一个像客户端的即可。
        "User-Agent": "curl/8.7.1",
    }
    data = json.dumps(body).encode("utf-8")

    def _open():  # 每次重试都重建 Request，避免复用已关闭的 body 流
        req = urllib.request.Request(
            f"{CONFIG['base_url']}/chat/completions",
            data=data, headers=headers, method="POST",
        )
        # ★★ 必须显式禁用代理 ★★
        # Windows 上 urllib 会去读注册表里的 ProxyEnable/ProxyServer（IE 设置），
        # 本机 Clash 留下的 127.0.0.1:7897 一旦被读到，请求就会挂死或半路断，
        # 报错还长得莫名其妙（FileNotFoundError / IncompleteRead / 120s 超时）。
        # 项目真身 core/config.py:16-23 那个 _enforce_direct_connection() 就是治这个病的。
        return _OPENER.open(req, timeout=CONFIG["timeout"])

    # ---- 网络层重试：网关偶发 502 / IncompleteRead / 读超时，重试几次基本都能过 ----
    # 注意要捕获 TimeoutError / ConnectionError（它们是 OSError 子类，
    # urllib 在读 body 阶段抛的是裸 socket 错误，既不是 URLError 也不是 HTTPError）。
    _RETRYABLE = (
        urllib.error.HTTPError,
        urllib.error.URLError,
        http.client.HTTPException,
        TimeoutError,
        ConnectionError,
        json.JSONDecodeError,
        KeyError,
    )
    if not stream:
        last_err: Exception | None = None
        for attempt in range(4):
            try:
                resp = _open()
                return json.loads(_read_all(resp).decode("utf-8"))["choices"][0]["message"]
            except _RETRYABLE as exc:
                last_err = exc
                if attempt < 3:
                    time.sleep(1.0 + attempt * 1.0)   # 1s / 2s / 3s 退避
        raise RuntimeError(f"LLM 请求连续失败：{last_err}") from last_err

    # ---- SSE 流式解析：每行形如 `data: {...}`，结束是 `data: [DONE]` ----
    resp = _open()

    def _gen():
        for raw in resp:
            line = raw.decode("utf-8").strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                return
            try:
                obj = json.loads(payload)
            except json.JSONDecodeError:
                continue
            delta = obj.get("choices", [{}])[0].get("delta", {})
            text = delta.get("content")
            if text:
                yield text

    return _gen()


def _read_all(resp: Any) -> bytes:
    """容错读完整 body：网关偶发 Content-Length 对不上，IncompleteRead 里带着已读部分，别丢。"""
    buf: list[bytes] = []
    while True:
        try:
            chunk = resp.read(65536)
        except http.client.IncompleteRead as exc:
            buf.append(exc.partial)
            break
        if not chunk:
            break
        buf.append(chunk)
    return b"".join(buf)


# =========================================================================== #
# 第 2 部分 · 工具层：注册表 + 真实现
# =========================================================================== #
#
# 项目真身用 `@tool` 装饰器自动生成 schema。
# 这里手写 schema，是为了让你看清 schema 到底长什么样、模型到底"看见"了什么。
#
# 工具 = 名字 + 描述（给模型看）+ 参数 JSON Schema + 真函数 + 返回字符串
# --------------------------------------------------------------------------- #

# 假数据：3 种商品在 2 个仓库的库存。真项目里是 JOIN 5 张表。
_STOCK_DB = [
    {"goods": "65W 氮化镓充电器", "warehouse": "中央仓", "qty": 40, "frozen": 0, "safety_min": 100},
    {"goods": "65W 氮化镓充电器", "warehouse": "华东分仓", "qty": 15, "frozen": 5, "safety_min": 100},
    {"goods": "20W 快充头", "warehouse": "中央仓", "qty": 320, "frozen": 0, "safety_min": 200},
    {"goods": "1.5m Type-C 线", "warehouse": "中央仓", "qty": 88, "frozen": 10, "safety_min": 150},
]

_ORDERS_DB = [
    {"no": "RK202611190001", "type": "入库", "status": "待审核", "qty": 200, "supplier": "深圳鑫源电子"},
    {"no": "CK202611180007", "type": "出库", "status": "待审核", "qty": 30, "customer": "杭州云仓科技"},
    {"no": "RK202611150002", "type": "入库", "status": "已完成", "qty": 500, "supplier": "东莞恒达塑胶"},
]


def tool_query_stock(keyword: str = "", warehouse: str = "") -> str:
    """查询实时库存，返回在库量、冻结量、可用量、安全库存线。"""
    rows = [
        r for r in _STOCK_DB
        if (not keyword or keyword in r["goods"]) and (not warehouse or warehouse in r["warehouse"])
    ]
    items = [
        {
            "goods": r["goods"],
            "warehouse": r["warehouse"],
            "quantity": r["qty"],
            "frozenQty": r["frozen"],
            "availableQty": r["qty"] - r["frozen"],   # 可用量 = 在库 - 冻结
            "safetyStockMin": r["safety_min"],
        }
        for r in rows
    ]
    return json.dumps(
        {
            "count": len(items),
            "sumAvailable": sum(i["availableQty"] for i in items),
            "items": items,
        },
        ensure_ascii=False,
    )


def tool_query_orders(status: str = "", order_type: str = "") -> str:
    """查询单据列表，可按状态（草稿/待审核/已完成）与类型（入库/出库）过滤。"""
    rows = [
        r for r in _ORDERS_DB
        if (not status or r["status"] == status) and (not order_type or r["type"] == order_type)
    ]
    return json.dumps({"count": len(rows), "items": rows}, ensure_ascii=False)


def tool_suggest_replenishment(warehouse: str = "") -> str:
    """生成补货建议：按安全库存线算缺口，建议补到安全库存。"""
    # ★ 注意 warehouse 这个参数：少了它，本工具会把所有仓库加总，
    #   和 query_stock(warehouse="中央仓") 的口径就不一致了 ——
    #   两个专家给出的可用量会打架，汇总时模型只能如实报"数据矛盾"。
    #   这就是"同一批数据不要重复查"之外，第二个必须守住的东西：**口径一致**。
    pool = [r for r in _STOCK_DB if not warehouse or warehouse in r["warehouse"]]
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in pool:
        if r["goods"] in seen:
            continue
        seen.add(r["goods"])
        available = sum(x["qty"] - x["frozen"] for x in pool if x["goods"] == r["goods"])
        gap = r["safety_min"] - available
        if gap > 0:
            rows.append({"goods": r["goods"], "availableQty": available,
                         "safetyStockMin": r["safety_min"], "suggestQty": gap})
    rows.sort(key=lambda x: x["suggestQty"], reverse=True)
    return json.dumps(
        {"count": len(rows), "warehouse": warehouse or "全部",
         "totalSuggestQty": sum(r["suggestQty"] for r in rows), "items": rows},
        ensure_ascii=False,
    )


# 注册表：名字 → (真函数, 给模型看的 schema)
TOOLS: dict[str, dict[str, Any]] = {
    "query_stock": {
        "fn": tool_query_stock,
        "schema": {
            "type": "function",
            "function": {
                "name": "query_stock",
                "description": (
                    "查询实时库存。适合回答「某商品还有多少货」「某个仓库的库存情况」。"
                    "总量、可用量、安全库存线都在返回里。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "keyword": {"type": "string", "description": "商品名称关键词，如「充电器」；留空查全部"},
                        "warehouse": {"type": "string", "description": "仓库名称，如「中央仓」；留空查全部仓库"},
                    },
                },
            },
        },
    },
    "query_orders": {
        "fn": tool_query_orders,
        "schema": {
            "type": "function",
            "function": {
                "name": "query_orders",
                "description": "查询单据列表。适合回答「哪些单还没审」「最近有哪些入库单」。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "status": {"type": "string", "enum": ["草稿", "待审核", "已完成"],
                                   "description": "单据状态；留空查全部"},
                        "order_type": {"type": "string", "enum": ["入库", "出库"],
                                       "description": "单据类型；留空查全部"},
                    },
                },
            },
        },
    },
    "suggest_replenishment": {
        "fn": tool_suggest_replenishment,
        "schema": {
            "type": "function",
            "function": {
                "name": "suggest_replenishment",
                "description": "生成补货建议。适合回答「该补多少货」「哪些商品需要补货」。"
                               "返回每个商品的可用量、安全库存线与建议补货量。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "warehouse": {"type": "string",
                                      "description": "仓库名称，如「中央仓」；留空则把所有仓库加总计算"},
                    },
                },
            },
        },
    },
}


def call_tool(name: str, args: dict[str, Any]) -> str:
    """执行工具。**永不抛异常**：出错也返回一句人话，让模型自己判断下一步。

    对比 workers.py:317  —— 那边是 `await asyncio.to_thread(tool.invoke, args)`，
    因为工具是同步 SQL；这里是纯内存计算，直接调即可。
    """
    entry = TOOLS.get(name)
    if entry is None:
        return json.dumps({"ok": False, "message": f"未注册的工具：{name}"}, ensure_ascii=False)
    try:
        return entry["fn"](**args)
    except Exception as exc:
        return json.dumps({"ok": False, "message": f"工具执行失败：{exc}"}, ensure_ascii=False)


# =========================================================================== #
# 第 3 部分 · 灵魂：Agent 内循环 ★★★★★
# =========================================================================== #
#
# 就这 30 行，是 "Chatbot" 和 "Agent" 的全部区别。
# 对照 workers.py:258-353（真身多了时间线埋点和线程池，逻辑完全一致）。
# --------------------------------------------------------------------------- #

def run_agent_loop(
    system_prompt: str,
    task: str,
    tool_names: list[str],
    *,
    max_rounds: int = 3,
    verbose: bool = True,
) -> tuple[str, int]:
    """跑一个专家：LLM ⟷ 工具，直到模型不再请求工具。

    返回 (最终文字结论, 实际工具调用次数)。
    """
    # ① 只把这个专家会用的工具 schema 给它 —— 这叫"能力窄化"
    schemas = [TOOLS[n]["schema"] for n in tool_names if n in TOOLS]

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": task},
    ]
    used = 0

    for round_no in range(max_rounds):
        # ② 问 LLM。注意 temperature 低 —— 专家要"照章办事"，不要发挥
        msg = chat(messages, tools=schemas, temperature=0.1, max_tokens=400)
        tool_calls = msg.get("tool_calls") or []

        # ③ 没请求工具 = 它认为活儿干完了
        if not tool_calls:
            text = (msg.get("content") or "").strip()
            if not text and used == 0 and round_no == 0:
                # 模型"礼貌性空回答"：一个工具没调、一个字没说 → 踢它一脚
                if verbose:
                    print("      ⚠ 模型空回答，追加一条强制指令重试")
                messages.append({"role": "user", "content":
                                 "你必须先调用工具拿真实数据，不允许空回答。"})
                continue
            return (text or "（未返回内容）"), used

        # ④ 把模型的"要调工具"这条消息原样放回上下文（关键！）
        messages.append(msg)

        # ⑤ 逐个执行，把结果作为 role=tool 消息追加
        for call in tool_calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}

            if verbose:
                print(f"      🔧 调用 {name}({json.dumps(args, ensure_ascii=False)})")

            result = call_tool(name, args)
            used += 1

            if verbose:
                preview = result if len(result) <= 110 else result[:110] + "…"
                print(f"         ← {preview}")

            messages.append({
                "role": "tool",
                "tool_call_id": call.get("id") or f"call_{used}",
                "content": result,
            })

    # ⑥ 轮次用尽：**摘掉 tools** 再问一次，逼它一定产出文字
    msg = chat(messages, tools=None, temperature=0.1, max_tokens=400)
    return (msg.get("content") or "").strip() or "（轮次用尽且无结论）", used


# =========================================================================== #
# 第 4 部分 · 支点：把"专家"包装成"工具" ★★★★★
# =========================================================================== #
#
# supervisor.py:171-306 干的就是这件事，只是包装得更细（埋点/缓存/异常）。
# 这里用最朴素的写法，让你看清本质：
#
#   主管根本没有"派活"这个动作 —— 它只是在"调工具"。
#   我们把"找库存专家"这个名字注册成一个工具，主管一调，专家就跑起来了。
# --------------------------------------------------------------------------- #

EXPERTS: dict[str, dict[str, Any]] = {
    "stock_expert": {
        "label": "库存查询专家",
        "system": (
            "你是「库存查询专家」。调用 query_stock 查真实数据后回答。\n"
            "规则：1) 必须查库，不许凭常识猜；2) 给出可用量并与安全库存线对比；"
            "3) 结论不超过 5 行，不要输出 JSON 原文。"
        ),
        "tools": ["query_stock"],
        "description": (
            "库存查询专家：查实时库存、在库量、冻结量、可用量。"
            "适合回答「某商品还有多少货」「中央仓库存够不够」。"
            "参数 task 用中文写清商品名、仓库名。"
        ),
    },
    "order_expert": {
        "label": "单据管理专家",
        "system": (
            "你是「单据管理专家」。调用 query_orders 查真实单据后回答。\n"
            "规则：1) 必须查库；2) 汇报单号、类型、状态、数量；"
            "3) 结论不超过 5 行，不要输出 JSON 原文。"
        ),
        "tools": ["query_orders"],
        "description": (
            "单据管理专家：查入库单/出库单及其状态（草稿/待审核/已完成）。"
            "适合回答「哪些单还没审」「最近有哪些入库单」。"
            "参数 task 用中文写清单据类型、状态。"
        ),
    },
    "alert_expert": {
        "label": "预警分析专家",
        "system": (
            "你是「预警分析专家」。调用 suggest_replenishment 算缺口后回答。\n"
            "规则：1) 必须算真实缺口，不许自己推算；"
            "2) 用户提到具体仓库时，**warehouse 参数必须填上**——"
            "不填会把所有仓库加总，和库存专家的口径打架；"
            "3) 指出最紧急的前 2 项；4) 结论不超过 5 行。"
        ),
        "tools": ["suggest_replenishment"],
        "description": (
            "预警分析专家：按安全库存线算缺口，给出建议补货量。"
            "适合回答「哪些货不够了」「该补多少」。参数 task 可留空。"
        ),
    },
}

# 专家的"工具壳"：主管看到的只是一个函数
SUPERVISOR_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": key,
            "description": cfg["description"],
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string",
                             "description": "交给该专家的具体子任务，中文，含商品/仓库/状态等条件"}
                },
            },
        },
    }
    for key, cfg in EXPERTS.items()
]

SUPERVISOR_PROMPT = """你是「WMS 调度主管」，负责把用户问题拆解后分派给专家。

【专家】
- stock_expert（库存查询专家）：实时库存、可用量、安全库存对比
- order_expert（单据管理专家）：入库单/出库单查询与状态
- alert_expert（预警分析专家）：低库存缺口、建议补货量

【规则】
1. 凡是问"具体数据"的问题（库存/单据/数量/缺口/补货），必须至少调用一个专家。你没有实时数据，凭常识回答等于编造。
2. 只有纯概念问题（"什么是安全库存"）才可以直接回答。
3. 一次可以调多个专家（会并行执行），但同一批数据不要重复查。
4. task 要具体：把商品名、仓库名、状态写进去。
5. 已拿到专家结论就不要重复派同一个专家。
"""

ANSWER_PROMPT = """你是「WMS 仓储顾问」。调度主管已让专家查完数据，请基于专家返回的真实数据回答。

要求：
1. 只用专家给的数据，绝不编造数字；缺数据就明说缺什么。
2. 中文 Markdown：先给结论（1-2 句），再给关键数据，最后给建议。
3. 控制在 200 字以内，不要输出 JSON，不要复述专家原文。
"""


# =========================================================================== #
# 第 5 部分 · 主管：计划 → 分派 → 汇总
# =========================================================================== #
# 对照 supervisor.py:454-540 · run_agent_chat()
# --------------------------------------------------------------------------- #

def _exec_expert(call: dict[str, Any], verbose: bool = True) -> dict[str, Any]:
    """执行"专家"这个工具：取名字 → 跑该专家的内循环 → 返回结论。"""
    fn = call.get("function", {})
    key = fn.get("name", "")
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except json.JSONDecodeError:
        args = {}

    cfg = EXPERTS.get(key)
    if cfg is None:
        return {"agent": key, "label": key, "content": f"未注册的专家：{key}"}

    task = (args.get("task") or "").strip()
    if verbose:
        print(f"   ▸ 分派给【{cfg['label']}】task={task!r}")

    content, used = run_agent_loop(
        cfg["system"], task, cfg["tools"], max_rounds=3, verbose=verbose
    )
    return {"agent": key, "label": cfg["label"], "content": content, "toolCalls": used}


def stream_answer(question: str, findings: list[dict[str, Any]]) -> str:
    """第二次 LLM：把专家结论喂进去，流式生成最终回答。

    对照 supervisor.py:543-581 · _stream_answer()
    """
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": ANSWER_PROMPT},
        {"role": "user", "content": question},
    ]
    if findings:
        block = "\n\n".join(
            f"### 专家{i}：{f['label']}\n{f['content'][:800]}"
            for i, f in enumerate(findings, start=1)
        )
        messages.append({
            "role": "user",
            "content": f"以下是各专家本轮返回的真实查询结果，请据此作答：\n\n{block}",
        })
    # ★ 概念题（findings 为空）**不要**追加"专家结果"那段。
    #   踩过的坑：追加一句"（本轮没有专家产出，请如实说明数据不足）"，
    #   模型会把它当成"用户要我做一次数据核查"，于是回答开头变成
    #   "本轮专家未返回任何数据，无法提供…"——用户只是问"什么是安全库存"而已。
    #   经验：给模型的每一句话都会被当作任务，兜底话术要分场景，别一句通用到底。

    print("\n" + "─" * 62)
    buffer: list[str] = []
    # 流式重试 2 次：网关偶发断连/空响应，重试比直接降级体验好得多。
    # 真身 supervisor.py:556-580 只有"一次流式 + 一次降级"，这里多给一次机会。
    for attempt in range(2):
        buffer.clear()
        try:
            for text in chat(messages, stream=True, temperature=0.3, max_tokens=600):
                buffer.append(text)
                print(text, end="", flush=True)
        except Exception as exc:
            print(f"\n   [流式第 {attempt + 1} 次失败：{exc}]")
            time.sleep(1.0)
            continue
        if "".join(buffer).strip():
            print()
            return "".join(buffer).strip()
        print(f"   [流式第 {attempt + 1} 次拿到空内容]")
        time.sleep(1.0)

    # 流式彻底不行 → 非流式兜底（真身也是这个套路）
    try:
        msg = chat(messages, temperature=0.3, max_tokens=600)
        answer = (msg.get("content") or "").strip()
        print(answer)
    except Exception as exc:
        answer = "本轮未能生成有效回答，请重试。"
        print(f"{answer} ({exc})")
    return answer


def ask(question: str) -> dict[str, Any]:
    """一轮完整对话：主管规划 → 分派专家 → 汇总流式回答。

    对照 supervisor.py:454-540 · run_agent_chat()
    """
    print(f"\n{'=' * 62}\n🧑 用户：{question}\n{'=' * 62}")

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SUPERVISOR_PROMPT},
        {"role": "user", "content": question},
    ]

    # ---- ① 主管决策（planner：token 给少点，它只需要输出"派谁"）----
    print("\n[1/3] 主管规划…")
    planner = chat(messages, tools=SUPERVISOR_TOOLS, temperature=0.2, max_tokens=200)
    calls = planner.get("tool_calls") or []

    # ---- ② 确定性兜底：该查库却没调工具 → 代码强行派单 ----
    #      对照 supervisor.py:64-96 · _force_call()
    if not calls:
        data_words = ("库存", "多少", "够不够", "哪些", "单据", "补货", "缺", "数量", "待审")
        if any(w in question for w in data_words) and "什么是" not in question:
            # 注意判断顺序和用词：先问"哪些单/单据"，再问"库存/多少"，最后才是"补货/缺口"。
            # 踩过的坑：把「不够」当 alert_expert 的触发词，会误伤「够不够」——
            # 「够不够」里真的含有子串「不够」！于是"查库存够不够"被派给了预警专家。
            # 经验：关键词路由的触发词要互相不包含，且按"最具体的先判"排序。
            if any(w in question for w in ("单", "待审", "入库", "出库")):
                key = "order_expert"
            elif any(w in question for w in ("库存", "多少", "够不够", "数量")):
                key = "stock_expert"
            elif any(w in question for w in ("补货", "缺", "预警", "要补")):
                key = "alert_expert"
            else:
                key = "stock_expert"
            print(f"   ⚠ 模型没调工具，代码强制兜底 → {key}")
            calls = [{
                "id": "forced-1",
                "function": {"name": key,
                             "arguments": json.dumps({"task": question}, ensure_ascii=False)},
            }]
        else:
            # 概念题：直接答，不问专家
            print("   → 判定为概念问题，无需查数")
            print("\n[2/3] 跳过专家\n[3/3] 直接生成回答…")
            answer = stream_answer(question, [])
            return {"answer": answer, "agentsUsed": 0, "toolCalls": 0}

    print(f"   → 决定分派 {len(calls)} 位专家：{[c.get('function', {}).get('name') for c in calls]}")

    # ---- ③ 并行执行专家（真身用 asyncio.gather；这里用线程池也能并行）----
    print("\n[2/3] 专家执行…")
    from concurrent.futures import ThreadPoolExecutor

    if len(calls) > 1:
        with ThreadPoolExecutor(max_workers=len(calls)) as pool:
            findings = list(pool.map(lambda c: _exec_expert(c, verbose=True), calls))
    else:
        findings = [_exec_expert(calls[0], verbose=True)]

    total_tools = sum(f.get("toolCalls", 0) for f in findings)

    # ---- ④ 汇总流式回答 ----
    print("\n[3/3] 汇总生成回答…")
    answer = stream_answer(question, findings)

    print(f"\n📊 统计：协同 {len(findings)} 位专家 · {total_tools} 次工具调用")
    return {"answer": answer, "agentsUsed": len(findings), "toolCalls": total_tools}


# =========================================================================== #
# 第 6 部分 · 跑起来
# =========================================================================== #

DEMO_QUESTIONS = [
    # ① 单专家 + 单工具
    "中央仓的充电器还有多少库存？可用量够不够？",
    # ② 专家之间无数据依赖，可并行
    "哪些货不够了需要补？顺便看看有没有还没审核的单子。",
    # ③ 概念题：走"不查库"的分支
    "什么是安全库存？",
]


def main() -> None:
    print(__doc__.strip().split("\n\n")[0])
    print("\n提示：把 DEMO_QUESTIONS 换成你自己的问题，或者改 CONFIG 换模型。\n")

    for q in DEMO_QUESTIONS:
        try:
            ask(q)
        except Exception as exc:
            print(f"\n[出错] {exc}")
        print()


if __name__ == "__main__":
    main()
