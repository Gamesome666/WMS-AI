"""调度主管：把 4 位专家当作工具调用，用 LangGraph StateGraph 编排。"""

from __future__ import annotations

import asyncio
import time
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

from app.agent import references as refs
from app.agent.prompts import ANSWER_PROMPT, SUPERVISOR_PROMPT, render_supervisor_prompt
from app.agent.registry import agent_label
from app.agent.skills import SKILL_SPECS, run_skill
from app.agent.tools_alert import ALERT_TOOLS
from app.agent.tools_ops import OPS_TOOLS
from app.agent.tools_order import ORDER_TOOLS, set_operator
from app.agent.tools_kb import KB_TOOLS
from app.agent.tools_master import MASTER_TOOLS, MASTER_WRITE_TOOLS
from app.agent.tools_quality import QUALITY_TOOLS
from app.agent.tools_stats import STATS_TOOLS
from app.agent.tools_stock import STOCK_TOOLS
from app.agent.workers import Timeline, message_text, run_worker
from app.core import runtime_config
from app.core.config import settings
from app.core.llm import get_llm

WORKER_TOOLSETS: dict[str, list[BaseTool]] = {
    "stock_agent": list(STOCK_TOOLS),
    "order_agent": list(ORDER_TOOLS),
    "alert_agent": list(ALERT_TOOLS),
    "stats_agent": list(STATS_TOOLS),
    "ops_agent": list(OPS_TOOLS),
    "quality_agent": list(QUALITY_TOOLS),
    "master_agent": list(MASTER_TOOLS) + list(MASTER_WRITE_TOOLS),
    "kb_agent": list(KB_TOOLS),
}

# --------------------------------------------------------------------------- #
# 数据类问题的确定性兜底（防止"没查库就作答"）
# --------------------------------------------------------------------------- #
_DATA_HINTS = (
    "库存", "可用", "够不够", "多少", "哪些", "几个", "几批", "单号", "单据",
    "入库单", "出库单", "待审", "预警", "低库存", "超储", "临期", "过期", "效期",
    "补货", "库位", "占用", "冻结", "盘点", "移库", "调整", "趋势", "统计", "流水",
    "批次", "供应商", "客户", "数量", "在库", "缺", "积压", "报告", "异常",
    # 写操作类：AI 代建草稿/主数据必须查主数据，不能凭常识作答
    "草稿", "创建", "生成", "帮我建", "建一张", "建个", "下单", "采购", "收货",
    "入库", "出库", "上架", "解冻", "报损",
    # 主数据类
    "分类", "主数据", "新增", "建档", "维护", "基础资料",
)
_CONCEPT_HINTS = ("什么是", "是什么", "怎么操作", "如何操作", "怎么用", "流程是什么", "为什么")
# 知识库（RAG）覆盖的问法：流程/制度/口径/规范/步骤 —— 这类问题靠检索原文，不靠模型记忆
_KB_HINTS = (
    "流程", "规范", "制度", "步骤", "怎么操作", "如何操作", "怎么用", "如何", "怎么审核",
    "审核流程", "口径", "定义", "规则", "SOP", "为什么", "什么是", "是什么", "区别",
    "注意事项", "权限", "怎么处理", "怎么解冻", "怎么盘点", "怎么移库", "怎么调整",
)


def _last_question(state: "_State") -> str:
    for msg in reversed(list(state.get("messages") or [])):
        if isinstance(msg, HumanMessage):
            return message_text(msg)
    return ""


def _force_call(state: "_State") -> dict[str, Any] | None:
    """数据类问题强制派专家；流程/制度类派知识库专家；纯寒暄才放行无工具作答。"""
    q = _last_question(state)
    if not q:
        return None

    rt = runtime_config.current()
    data_hit = any(h in q for h in _DATA_HINTS)
    strong_data = any(
        h in q for h in ("库存", "多少", "哪些", "单号", "预警", "补货", "库位", "效期", "金额")
    )
    kb_hit = any(h in q for h in _KB_HINTS) or any(h in q for h in _CONCEPT_HINTS)
    kb_on = rt.flag("rag_enabled", True) and rt.agent_enabled("kb_agent")

    # 流程/制度/概念类 → 知识库检索（有 RAG 就走 RAG，没开才退回不调工具）
    if kb_hit and not strong_data and kb_on:
        return {"name": "kb_agent", "args": {"task": q}, "id": "forced-kb"}

    if not data_hit:
        return None
    if any(h in q for h in _CONCEPT_HINTS) and not strong_data:
        return {"name": "kb_agent", "args": {"task": q}, "id": "forced-kb"} if kb_on else None

    # 体检/报告类 → 技能；其余按关键词路由到最相关专家
    if any(h in q for h in ("体检", "健康", "整体", "异常", "报告")):
        return {"name": "skill_stock_health_report", "args": {}, "id": "forced-health"}
    if any(h in q for h in ("补多少", "要不要下单", "采购计划", "补货计划")):
        return {"name": "skill_replenishment_plan", "args": {}, "id": "forced-replenish"}
    if any(h in q for h in ("积压", "没审", "卡住", "卡在")):
        return {"name": "skill_order_pipeline_review", "args": {}, "id": "forced-pipeline"}

    if any(h in q for h in ("单号", "单据", "入库单", "出库单", "待审", "草稿")):
        name = "order_agent"
    elif any(h in q for h in ("分类", "主数据", "新建分类", "建分类", "商品档案", "供应商", "客户")):
        name = "master_agent"
    elif any(h in q for h in ("预警", "低库存", "超储", "临期", "过期", "补货", "缺")):
        name = "alert_agent"
    elif any(h in q for h in ("库位", "占用", "上架", "放不下")):
        name = "ops_agent"
    elif any(h in q for h in ("冻结", "批次", "处置", "效期")):
        name = "quality_agent"
    elif any(h in q for h in ("趋势", "统计", "分布")):
        name = "stats_agent"
    else:
        name = "stock_agent"
    return {"name": name, "args": {"task": q}, "id": f"forced-{name}"}

# 时延控制：planning 少输出、回答限长、专家摘要压缩后再喂给回答模型
PLANNER_MAX_TOKENS = 200
ANSWER_MAX_TOKENS = 600
FINDING_PER_LIMIT = 800
FINDING_TOTAL_LIMIT = 2400

EXPERT_DESCRIPTIONS: dict[str, str] = {    "stock_agent": (
        "库存查询专家：查实时库存、可用量（quantity-frozen_qty）、批次、库位、库存流水、库位结构。"
        "适合回答「某商品还有多少货」「某个仓库/库位的库存情况」「最近出入库流水」。"
        "参数 task 用中文写清要查什么，例如「查中央仓(warehouse_id=1)所有充电器类商品的库存与可用量」。"
    ),
    "order_agent": (
        "单据管理专家：查入库单/出库单/移库单/调整单/盘点单/冻结单，也可代建入库/出库草稿单（source=ai）。"
        "适合回答「最近有哪些待审核入库单」「帮我建一张出库草稿」。"
        "参数 task 用中文写清单据类型、状态、商品、数量、仓库、库位。"
    ),
    "alert_agent": (
        "预警分析专家：低库存、超储、临期预警与补货建议。"
        "适合回答「哪些商品快不够了」「要不要补货、补多少」「哪些批次快过期」。"
        "参数 task 用中文写清关注的仓库和判断口径。"
    ),
    "stats_agent": (
        "统计分析专家：出入库趋势、库存结构（按分类/仓库）、单据状态分布。"
        "适合回答「最近 7 天出入库趋势」「哪类商品库存占比最高」「单据各状态数量」。"
        "参数 task 用中文写清统计维度、时间范围。"
    ),
    "ops_agent": (
        "库位与作业专家：库位占用率（超载/空闲）、库区与库位库存分布、上架库位建议。"
        "适合回答「A 区放得下吗」「哪些库位快满了」「这批货该放哪个库位」。"
        "参数 task 用中文写清仓库/库区/商品与数量。"
    ),
    "quality_agent": (
        "效期与质检专家：冻结单查询、效期风险分层（已过期/7/15/30 天）、临期处置建议、批次全链路追溯。"
        "适合回答「哪些货快过期、该怎么处理」「这批为什么被冻结」「某批次从入到出的全过程」。"
        "参数 task 用中文写清仓库、批次号或关注的天数。"
    ),
    "master_agent": (
        "主数据专家：商品分类的新建与检索，以及商品/仓库/库位/供应商/客户的检索（名称→ID）。"
        "适合回答「帮我建一个分类」「有没有 XX 这个分类/商品/供应商」「把这个商品挂到某分类下」。"
        "建分类参数：category_name（必填）、parent（父级 id/编码/名称，可空）、category_code（可空自动生成）、order_num。"
        "参数 task 用中文写清要建什么、挂在哪个父级下、编码与排序。"
    ),
    "kb_agent": (
        "知识库专家：向量检索项目知识库（SOP、操作规范、接口契约、字段口径、常见问题），返回带出处的原文片段。"
        "适合回答「入库单怎么审核」「冻结怎么解冻」「安全库存口径是什么」「盘点差异怎么处理」这类流程/制度问题。"
        "参数 task 用中文写清要查的流程或概念，越具体越好。"
    ),
    "skill_stock_health_report": (        "复合技能（无需 task）：一次返回库存总量/可用量、低库存、超储、30 天临期与近 7 天趋势的体检报告。"
        "用户要「体检报告」「库存健康状况」「有没有异常」时用它。可选参数 warehouse_id / top。"
    ),
    "skill_replenishment_plan": (
        "复合技能（无需 task）：低库存明细 + 历史供应商 + 建议补货量 + 是否已生成 AI 草稿。"
        "用户问「该怎么补货」「补多少」「要不要下单」时用它。可选参数 warehouse_id / top。"
    ),
    "skill_order_pipeline_review": (
        "复合技能（无需 task）：各类型各状态单据数量 + 超过 N 天未审核的清单。"
        "用户问「单据有没有积压」「有没有卡住没审的」时用它。可选参数 overdue_days。"
    ),
}


class SkillArgs(BaseModel):
    """技能的入参：全部可选，不需要写 task。"""

    task: str = Field(default="", description="可留空；技能不需要任务描述")
    warehouse_id: int | None = Field(default=None, description="仓库ID，留空表示全部仓库")
    days: int | None = Field(default=None, description="关注天数（临期/趋势口径）")
    top: int | None = Field(default=None, description="返回条数上限")
    overdue_days: int | None = Field(default=None, description="单据巡检：超过多少天未审核算超期")


class ExpertTaskArgs(BaseModel):
    task: str = Field(
        default="",
        description="交给该专家的具体子任务描述，中文，包含商品/仓库/天数/状态等条件；留空则按用户原问题处理",
    )


def _render_prompt(expert_tools: list[BaseTool]) -> str:
    """按本轮真实绑定的工具渲染主管提示词——自定义 Agent 也会出现在清单里。"""
    expert_lines: list[str] = []
    skill_lines: list[str] = []
    for t in expert_tools:
        desc = (t.description or "").strip().replace("\n", " ")
        if len(desc) > 180:
            desc = desc[:180] + "…"
        line = f"- {t.name}：{desc}"
        if t.name.startswith("skill_"):
            skill_lines.append(line)
        else:
            expert_lines.append(line)
    try:
        return render_supervisor_prompt(expert_lines, skill_lines)
    except Exception as exc:  # noqa: BLE001
        print(f"[prompt] render failed: {exc}")
        return SUPERVISOR_PROMPT


def _make_expert_tools(
    timeline: Timeline,
    stats: dict[str, Any],
    cache: dict[str, str],
) -> tuple[list[BaseTool], dict[str, BaseTool]]:
    """专家即工具；同一位专家本轮重复派发时直接复用缓存结论，不再重跑。"""
    tools: list[BaseTool] = []

    # L2-b：内置专家额外挂的 HTTP 工具（sys_agent_tool 里 agent_key 写内置专家名）
    _http_overrides: dict[str, Any] = {}
    try:
        from app.agent import dynamic as _dyn

        _http_overrides = _dyn.load_tool_overrides()
    except Exception as exc:  # noqa: BLE001
        print(f"[http] load overrides failed: {exc}")

    def _factory(key: str, label: str, dyn: Any = None):
        async def _run(task: str = "") -> str:
            
            # 主管偶尔会漏给 task；此时回落到用户原问题，避免整轮空转
            task = (task or "").strip() or str(stats.get("question") or "").strip() or "请按业务常识处理该问题"
            cached = cache.get(key)
            if cached is not None:
                handle = await timeline.begin(
                    "delegate",
                    agent_name=key,
                    agent_label_value=label,
                    title=f"调度主管 → {label}（复用本轮结论）",
                    input_={"task": task, "cached": True},
                )
                await timeline.finish(
                    handle,
                    step_type="delegate",
                    status="success",
                    summary="命中本轮缓存，复用已有结论，未重复查询",
                    output={"cached": True},
                    duration_ms=0,
                )
                return f"（本轮已执行过该专家，以下为缓存的结论，不再重复查询）\n{cached}"

            handle = await timeline.begin(
                "delegate",
                agent_name=key,
                agent_label_value=label,
                title=f"调度主管 → {label}",
                input_={"task": task},
            )
            started = time.perf_counter()
            status = "success"
            try:
                if dyn is not None:
                    result = await run_worker(
                        key,
                        task,
                        timeline,
                        dyn.tools,
                        label_override=dyn.label,
                        prompt_override=dyn.prompt,
                        model_override=dyn.model_override,
                    )
                else:
                    base = list(WORKER_TOOLSETS[key])
                    extra = _http_overrides.get(key) or []
                    if extra:  # L2-b：内置专家额外挂的外部 HTTP 工具
                        base = base + [t for t in extra if t.name not in {b.name for b in base}]
                    result = await run_worker(key, task, timeline, base)
                content = result.content
                used = result.tool_calls
                stats["tool_calls"] += used
                if key not in stats["agents"]:
                    stats["agents"].append(key)
                cache[key] = content
            except Exception as exc:  # noqa: BLE001
                status = "error"
                content = f"专家执行失败：{exc}"
                used = 0
            duration = int((time.perf_counter() - started) * 1000)
            await timeline.finish(
                handle,
                step_type="delegate",
                status=status,
                summary=(content or "")[:200].replace("\n", " "),
                output={"answer": content[:4000], "toolCalls": used},
                duration_ms=duration,
            )
            return content

        return _run

    rt = runtime_config.current()
    for key, label in ((k, agent_label(k)) for k in WORKER_TOOLSETS if rt.agent_enabled(k)):
        tools.append(
            StructuredTool.from_function(
                coroutine=_factory(key, label),
                name=key,
                description=EXPERT_DESCRIPTIONS[key],
                args_schema=ExpertTaskArgs,
            )
        )

    # 动态 Agent（管理员在「AI 设置 → 自定义 Agent」里发布）：提示词/工具全来自 DB
    try:
        from app.agent import dynamic as dyn_mod

        for dkey, dyn in dyn_mod.load().items():
            if dkey in WORKER_TOOLSETS:  # 与内置键冲突时以内置为准
                continue
            if not dyn.tools:
                print(f"[dynamic] skip {dkey}: 未绑定任何工具")
                continue
            tools.append(
                StructuredTool.from_function(
                    coroutine=_factory(dkey, dyn.label, dyn),
                    name=dkey,
                    description=dyn.description,
                    args_schema=ExpertTaskArgs,
                )
            )
    except Exception as exc:  # noqa: BLE001 - 动态装配失败不能拖垮内置团队
        print(f"[dynamic] attach agents failed: {exc}")
    # 技能：不跑 worker 循环，直接执行复合编排（内部并行调底层工具，不消耗 LLM 轮次）
    for spec in SKILL_SPECS:
        key = spec["key"]
        label = spec["label"]
        if not rt.agent_enabled(key):
            continue

        async def _run_skill(
            task: str = "",
            warehouse_id: int | None = None,
            days: int | None = None,
            top: int | None = None,
            overdue_days: int | None = None,
            _key: str = key,
            _label: str = label,
        ) -> str:
            args: dict[str, Any] = {}
            if warehouse_id is not None:
                args["warehouse_id"] = warehouse_id
            if days is not None:
                args["days"] = days
            if top is not None:
                args["top"] = top
            if overdue_days is not None:
                args["overdue_days"] = overdue_days

            handle = await timeline.begin(
                "delegate",
                agent_name=_key,
                agent_label_value=_label,
                title=f"调度主管 → {_label}（技能）",
                input_=args or {"skill": _key},
            )
            started = time.perf_counter()
            status = "success"
            try:
                content = await run_skill(_key, args)
                stats.setdefault("skills", []).append(_key)
                if _key not in stats["agents"]:
                    stats["agents"].append(_key)
                cache[_key] = content
            except Exception as exc:  # noqa: BLE001
                status = "error"
                content = f"技能执行失败：{exc}"
            await timeline.finish(
                handle,
                step_type="delegate",
                status=status,
                summary=(content or "")[:200].replace("\n", " "),
                output={"answer": (content or "")[:4000]},
                duration_ms=int((time.perf_counter() - started) * 1000),
            )
            return content

        tools.append(
            StructuredTool.from_function(
                coroutine=_run_skill,
                name=key,
                description=EXPERT_DESCRIPTIONS[key],
                args_schema=SkillArgs,
            )
        )
    return tools, {t.name: t for t in tools}


class _State(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    rounds: int


def _build_graph(
    timeline: Timeline,
    expert_tools: list[BaseTool],
    expert_map: dict[str, BaseTool],
    plan_holder: dict[str, Any],
):
    max_rounds = max(1, settings.max_expert_rounds)
    # 配置 2 → 只做 1 轮真实分派；第 2 轮不再调 LLM，直接进入汇总（省 5~7s）
    dispatch_rounds = max(1, max_rounds - 1)

    async def supervisor_node(state: _State) -> dict[str, Any]:
        rounds = int(state.get("rounds", 0) or 0)
        if rounds >= dispatch_rounds:
            return {"rounds": rounds, "messages": [AIMessage(content="（专家数据已收集完毕，进入汇总）")]}

        llm = get_llm(max_tokens=PLANNER_MAX_TOKENS).bind_tools(expert_tools)
        ai = await llm.ainvoke(state["messages"])
        calls = getattr(ai, "tool_calls", None) or []

        # 确定性兜底：凡是数据类问题，模型若一个工具都不调，就强制派一个最相关的专家/技能。
        # 目的：杜绝"没查库就凭常识作答"的幻觉，这条不依赖提示词自觉。
        if rounds == 0 and not calls:
            forced = _force_call(state)
            if forced is not None:
                ai = AIMessage(content="", tool_calls=[forced])
                calls = [forced]

        if rounds == 0 and plan_holder.get("handle") is not None:
            handle = plan_holder.pop("handle")
            names = "、".join(agent_label(c["name"]) for c in calls) if calls else "无需专家"
            await timeline.finish(
                handle,
                step_type="plan",
                status="success",
                summary=f"分派：{names}",
                output={"experts": [c["name"] for c in calls]},
                duration_ms=timeline.elapsed_ms(),
            )
        return {"rounds": rounds + 1, "messages": [ai]}

    async def _run_expert(call: dict[str, Any]) -> ToolMessage:
        name = call.get("name") or ""
        call_id = call.get("id") or name
        tool = expert_map.get(name)
        if tool is None:
            return ToolMessage(content=f"未注册的专家：{name}", tool_call_id=call_id)
        args = call.get("args") or {}
        content = await tool.ainvoke(args)
        # 收集专家/技能返回里的 _refs 提示（主管这一层也要收，技能才有机会贡献引用）
        try:
            refs.capture(content)
        except Exception as _exc:  # noqa: BLE001
            print(f'[refs] supervisor capture failed: {_exc!r}')
        return ToolMessage(content=str(content), tool_call_id=call_id)

    async def experts_node(state: _State) -> dict[str, Any]:
        """同一轮的多个专家并行执行（彼此无数据依赖）。"""
        last = state["messages"][-1]
        calls = list(getattr(last, "tool_calls", None) or [])
        if not calls:
            return {"messages": []}

        # return_exceptions=True：单个专家异常不拖垮整轮
        results = await asyncio.gather(*[_run_expert(c) for c in calls], return_exceptions=True)

        out: list[Any] = []
        for call, res in zip(calls, results):
            name = call.get("name") or ""
            call_id = call.get("id") or name
            if isinstance(res, BaseException):
                label = agent_label(name)
                reason = str(res) or res.__class__.__name__
                handle = await timeline.begin(
                    "delegate",
                    agent_name=name,
                    agent_label_value=label,
                    title=f"调度主管 → {label}（异常）",
                    input_={"task": (call.get("args") or {}).get("task"), "error": True},
                )
                await timeline.finish(
                    handle,
                    step_type="delegate",
                    status="error",
                    summary=f"执行异常：{reason}"[:200],
                    output={"error": reason},
                    duration_ms=0,
                )
                out.append(ToolMessage(content=f"专家执行异常：{reason}", tool_call_id=call_id))
            else:
                out.append(res)
        return {"messages": out}

    def route(state: _State) -> str:
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and (getattr(last, "tool_calls", None) or []):
            return "experts"
        return END

    graph = StateGraph(_State)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("experts", experts_node)
    graph.set_entry_point("supervisor")
    graph.add_conditional_edges("supervisor", route, {"experts": "experts", END: END})
    graph.add_edge("experts", "supervisor")
    return graph.compile()


def _collect_findings(messages: list[Any]) -> list[dict[str, str]]:
    """从图状态中收集专家结论（ToolMessage），按调用顺序。"""
    id_to_agent: dict[str, str] = {}
    findings: list[dict[str, str]] = []
    for message in messages:
        if isinstance(message, AIMessage):
            for call in getattr(message, "tool_calls", None) or []:
                call_id = call.get("id")
                if call_id:
                    id_to_agent[call_id] = call.get("name") or "expert"
        elif isinstance(message, ToolMessage):
            key = id_to_agent.get(getattr(message, "tool_call_id", "") or "", "expert")
            findings.append({"agent": key, "label": agent_label(key), "content": message_text(message)})
    return findings


def _findings_block(findings: list[dict[str, str]]) -> str:
    """只喂专家摘要（每位 ≤800 字、合计 ≤2400 字），不重复塞原始工具结果。"""
    if not findings:
        return "（本轮没有专家产出，请如实说明数据不足。）"
    chunks: list[str] = []
    total = 0
    for idx, f in enumerate(findings, start=1):
        body = (f["content"] or "").strip()[:FINDING_PER_LIMIT]
        block = f"### 专家{idx}：{f['label']}（{f['agent']}）\n{body}"
        if total + len(block) > FINDING_TOTAL_LIMIT:
            chunks.append("……（其余专家结论已省略）")
            break
        chunks.append(block)
        total += len(block)
    return "\n\n".join(chunks)


async def run_agent_chat(
    *,
    session_id: str,
    message_id: int,
    question: str,
    history: list[Any],
    timeline: Timeline,
    username: str | None = None,
    user_id: int | None = None,
) -> dict[str, Any]:
    """一轮完整对话：计划 → 专家分派 → 汇总流式回答。返回 {answer, agentsUsed, toolCalls, durationMs}。"""
    started = time.perf_counter()
    set_operator(username, user_id)

    plan_handle = await timeline.begin(
        "plan",
        agent_name="main_agent",
        agent_label_value=agent_label("main_agent"),
        title="理解问题并制定调度计划",
        input_={"question": question},
    )
    stats: dict[str, Any] = {"agents": [], "tool_calls": 0, "question": question}
    cache: dict[str, str] = {}
    expert_tools, expert_map = _make_expert_tools(timeline, stats, cache)
    plan_holder: dict[str, Any] = {"handle": plan_handle}
    graph = _build_graph(timeline, expert_tools, expert_map, plan_holder)

    initial_messages: list[Any] = [SystemMessage(content=_render_prompt(expert_tools))]
    initial_messages.extend(history)
    initial_messages.append(HumanMessage(content=question))

    final_state = await graph.ainvoke(
        {"messages": initial_messages, "rounds": 0},
        config={"recursion_limit": 40},
    )

    if plan_holder.get("handle") is not None:  # 兜底：正常情况已在上游收尾
        handle = plan_holder.pop("handle")
        await timeline.finish(handle, step_type="plan", status="success", summary="无需分派专家", duration_ms=timeline.elapsed_ms())

    findings = _collect_findings(final_state.get("messages", []))
    agents_used = len(stats["agents"])
    tool_calls = int(stats["tool_calls"])
    skills_used = [s for s in stats.get("skills", [])]
    expert_used = [a for a in stats["agents"] if not str(a).startswith("skill_")]

    summary_handle = await timeline.begin(
        "summary",
        agent_name="main_agent",
        agent_label_value=agent_label("main_agent"),
        title="汇总专家结论",
        input_={"agents": stats["agents"], "toolCalls": tool_calls},
    )
    await timeline.finish(
        summary_handle,
        step_type="summary",
        status="success",
        summary=(f"启用 {len(expert_used)} 位专家、{len(skills_used)} 个技能，"
                 f"{tool_calls} 次工具调用，{len(findings)} 份结论"),
        duration_ms=timeline.elapsed_ms(),
    )

    answer_handle = await timeline.begin(
        "answer",
        agent_name="main_agent",
        agent_label_value=agent_label("main_agent"),
        title="调度主管 → 生成最终回答",
        input_=None,
    )
    answer_started = time.perf_counter()
    answer = await _stream_answer(question, history, findings, timeline)
    answer_ms = int((time.perf_counter() - answer_started) * 1000)
    await timeline.finish(
        answer_handle,
        step_type="answer",
        status="success",
        summary=f"回答 {len(answer)} 字",
        duration_ms=answer_ms,
    )

    return {
        "answer": answer,
        "agentsUsed": agents_used,
        "toolCalls": tool_calls,
        "skillsUsed": skills_used,
        "durationMs": int((time.perf_counter() - started) * 1000),
    }


async def _stream_answer(
    question: str,
    history: list[Any],
    findings: list[dict[str, str]],
    timeline: Timeline,
) -> str:
    messages: list[Any] = [SystemMessage(content=ANSWER_PROMPT)]
    messages.extend(history[-8:])
    messages.append(HumanMessage(content=question))
    messages.append(
        HumanMessage(content=f"以下是各专家本轮返回的真实查询结果，请据此作答：\n\n{_findings_block(findings)}")
    )

    buffer: list[str] = []
    try:
        llm = get_llm(streaming=True, max_tokens=ANSWER_MAX_TOKENS)
        async for chunk in llm.astream(messages):
            text = message_text(chunk)
            if text:
                buffer.append(text)
                await timeline._emit("delta", {"text": text})  # noqa: SLF001 - 同一通道
    except Exception as exc:  # noqa: BLE001
        print(f"[answer] stream failed: {exc}")

    answer = "".join(buffer).strip()
    if answer:
        return answer

    # 流式失败兜底：非流式再问一次
    try:
        result = await get_llm(max_tokens=ANSWER_MAX_TOKENS).ainvoke(messages)
        answer = message_text(result).strip()
    except Exception as exc:  # noqa: BLE001
        answer = ""
        print(f"[answer] fallback failed: {exc}")
    if not answer:
        answer = "抱歉，本轮未能生成有效回答，请稍后重试或换一种问法。"
    await timeline._emit("delta", {"text": answer})  # noqa: SLF001
    return answer
