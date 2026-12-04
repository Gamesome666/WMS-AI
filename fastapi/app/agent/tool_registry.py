"""工具注册表：把散落在各 tools_*.py 里的工具汇总成 `名称 → BaseTool`。

作用
- 动态 Agent（L2-a）按 `sys_agent_tool` 里勾选的工具名绑定，无需改代码；
- 服务启动时把工具元数据同步进 `sys_tool`，管理员页面才能"看见工具、勾工具"；
- 写操作工具（会落库/建单/改主数据）在同步时打上 write_access=1，页面默认不勾。

新增一个代码级工具后，只要它出现在某个 `*_TOOLS` 列表里，重启即自动进目录。
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool

from app.agent.tools_alert import ALERT_TOOLS
from app.agent.tools_kb import KB_TOOLS
from app.agent.tools_master import MASTER_TOOLS, MASTER_WRITE_TOOLS
from app.agent.tools_ops import OPS_TOOLS
from app.agent.tools_order import ORDER_TOOLS
from app.agent.tools_quality import QUALITY_TOOLS
from app.agent.tools_stats import STATS_TOOLS
from app.agent.tools_stock import STOCK_TOOLS

# 写操作：会真正落库或改动业务/主数据，挂给动态 Agent 时需显式授权
WRITE_TOOL_NAMES = {t.name for t in MASTER_WRITE_TOOLS} | {
    "create_inbound_draft",
    "create_outbound_draft",
}

# 中文短名：只用于页面展示，LLM 看到的仍是 description
_LABELS: dict[str, str] = {
    "query_stock": "查库存",
    "query_stock_flow": "查库存流水",
    "query_location_structure": "查库位结构",
    "query_inbound_orders": "查入库单",
    "query_outbound_orders": "查出库单",
    "create_inbound_draft": "建入库草稿",
    "create_outbound_draft": "建出库草稿",
    "query_low_stock": "查低库存",
    "query_over_stock": "查超储积压",
    "query_expiring_stock": "查临期商品",
    "suggest_replenishment": "补货建议",
    "query_io_trend": "出入库趋势",
    "query_stock_structure": "库存结构分析",
    "query_order_status_dist": "单据状态分布",
    "query_location_utilization": "库位利用率",
    "query_location_occupancy": "库位占用明细",
    "suggest_putaway": "上架建议",
    "query_freeze_orders": "查冻结明细",
    "query_expiry_risk": "效期风险",
    "suggest_disposal": "处置建议",
    "query_batch_trace": "批次追溯",
    "query_category_options": "查分类字典",
    "create_category": "新建分类",
    "query_goods_options": "查商品字典",
    "query_location_options": "查库位字典",
    "query_warehouse_options": "查仓库字典",
    "query_supplier_options": "查供应商字典",
    "query_customer_options": "查客户字典",
    "search_knowledge_base": "检索知识库",
}

_GROUPS = [
    ("stock", STOCK_TOOLS),
    ("order", ORDER_TOOLS),
    ("alert", ALERT_TOOLS),
    ("stats", STATS_TOOLS),
    ("ops", OPS_TOOLS),
    ("quality", QUALITY_TOOLS),
    ("master", MASTER_TOOLS),
    ("kb", KB_TOOLS),
]


def _build() -> tuple[dict[str, BaseTool], dict[str, str]]:
    tools: dict[str, BaseTool] = {}
    group_of: dict[str, str] = {}
    for group, items in _GROUPS:
        for t in items:
            if not isinstance(t, BaseTool):
                continue
            tools[t.name] = t
            group_of[t.name] = group
    return tools, group_of


TOOLS: dict[str, BaseTool]
TOOL_GROUP: dict[str, str]
TOOLS, TOOL_GROUP = _build()


def get(name: str) -> BaseTool | None:
    return TOOLS.get(name)


def name_of(tool: BaseTool) -> str:
    return getattr(tool, "name", "") or ""


def to_rows() -> list[dict[str, Any]]:
    """给 `sys_tool` 同步用的元数据行。"""
    rows: list[dict[str, Any]] = []
    for name, tool in TOOLS.items():
        desc = (getattr(tool, "description", "") or "").strip()
        try:
            schema = tool.args_schema.model_json_schema()  # type: ignore[union-attr]
            import json

            args_json = json.dumps(schema, ensure_ascii=False)
        except Exception:  # noqa: BLE001
            args_json = None
        rows.append(
            {
                "tool_name": name,
                "label": _LABELS.get(name, name),
                "description": desc[:2000],
                "args_schema": args_json,
                "impl_type": "builtin",
                "impl_ref": name,
                "write_access": 1 if name in WRITE_TOOL_NAMES else 0,
                "group_name": TOOL_GROUP.get(name, "other"),
            }
        )
    return rows


def resolve(names: list[str]) -> list[BaseTool]:
    """按名称取工具；未知名称静默跳过（DB 里留了已下线工具也不至于报错）。"""
    out: list[BaseTool] = []
    for n in names:
        t = TOOLS.get(str(n))
        if t is not None:
            out.append(t)
    return out
