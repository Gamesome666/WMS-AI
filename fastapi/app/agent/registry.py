"""团队编制（契约 10.3）：1 位调度主管 + 7 位专家 + 3 个技能，工具名与契约完全一致。

role 取值：
- `manager` 调度主管
- `worker`  专家（内部会调 LLM 做多轮工具循环）
- `skill`   复合技能（内部并行编排底层工具、不调 LLM，纯数据装配）
"""

from __future__ import annotations

from typing import Any

TEAM: list[dict[str, Any]] = [
    {
        "key": "main_agent",
        "label": "调度主管",
        "role": "manager",
        "description": "理解意图、拆解任务、分派专家或技能，汇总结论后给出最终答案",
        "tools": [],
    },
    {
        "key": "stock_agent",
        "label": "库存查询专家",
        "role": "worker",
        "description": "实时库存 / 库存流水 / 库位结构查询",
        "tools": [
            {"name": "query_stock", "label": "查询实时库存", "description": "按商品、仓库、批次、库位查询实时库存与可用量"},
            {"name": "query_stock_flow", "label": "查询库存流水", "description": "按商品/业务类型/天数查询出入库与调整流水"},
            {"name": "query_location_structure", "label": "查询库位结构", "description": "按仓库/库区统计库位数量与占用情况"},
        ],
    },
    {
        "key": "order_agent",
        "label": "单据管理专家",
        "role": "worker",
        "description": "入库 / 出库 / 移库 / 调整 / 盘点 / 冻结单据查询与 AI 草稿创建",
        "tools": [
            {"name": "query_inbound_orders", "label": "查询入库单", "description": "按状态、单号、仓库、天数查询入库单"},
            {"name": "query_outbound_orders", "label": "查询出库单", "description": "按状态、单号、仓库、天数查询出库单"},
            {"name": "query_other_orders", "label": "查询其他单据", "description": "查询移库单、调整单、盘点单、冻结单"},
            {"name": "create_inbound_draft", "label": "创建入库草稿", "description": "AI 代建 status=0 的入库草稿单（source=ai）"},
            {"name": "create_outbound_draft", "label": "创建出库草稿", "description": "AI 代建 status=0 的出库草稿单（source=ai），创建前逐行校验可用库存"},
        ],
    },
    {
        "key": "alert_agent",
        "label": "预警分析专家",
        "role": "worker",
        "description": "低库存 / 超储 / 临期预警与补货建议",
        "tools": [
            {"name": "query_low_stock", "label": "查询低库存", "description": "按商品汇总在库量低于安全库存下限的商品"},
            {"name": "query_over_stock", "label": "查询超储商品", "description": "汇总在库量高于安全库存上限的商品"},
            {"name": "query_expiring_stock", "label": "查询临期库存", "description": "查询 N 天内到期且仍有库存的批次"},
            {"name": "suggest_replenishment", "label": "生成补货建议", "description": "按安全库存上限与实际可用量计算建议补货量"},
        ],
    },
    {
        "key": "stats_agent",
        "label": "统计分析专家",
        "role": "worker",
        "description": "出入库趋势 / 库存结构 / 单据状态分布",
        "tools": [
            {"name": "query_io_trend", "label": "查询出入库趋势", "description": "按天统计入库量与出库量（无数据补 0）"},
            {"name": "query_stock_structure", "label": "查询库存结构", "description": "按商品分类或仓库统计库存数量与金额占比"},
            {"name": "query_order_status_dist", "label": "查询单据状态分布", "description": "统计入库/出库单各状态的数量分布"},
        ],
    },
    {
        "key": "ops_agent",
        "label": "库位与作业专家",
        "role": "worker",
        "description": "库位占用率 / 库区库存分布 / 上架库位建议",
        "tools": [
            {
                "name": "query_location_utilization",
                "label": "查询库位占用率",
                "description": "按 SUM(库存)/容量上限 计算占用率，找出超载与空闲库位",
            },
            {
                "name": "query_location_occupancy",
                "label": "查询库位库存分布",
                "description": "库区或库位维度的库存数量、SKU 数与占用率",
            },
            {
                "name": "suggest_putaway",
                "label": "生成上架建议",
                "description": "按同类商品已有库位 + 剩余容量给出上架库位建议",
            },
        ],
    },
    {
        "key": "quality_agent",
        "label": "效期与质检专家",
        "role": "worker",
        "description": "冻结单 / 效期风险分层 / 处置建议 / 批次追溯",
        "tools": [
            {"name": "query_freeze_orders", "label": "查询冻结单", "description": "按状态、天数、仓库查询冻结单及冻结原因"},
            {"name": "query_expiry_risk", "label": "查询效期风险", "description": "按已过期 / ≤7 天 / ≤15 天 / ≤30 天分层统计临期库存"},
            {"name": "suggest_disposal", "label": "生成处置建议", "description": "临期/过期批次按促销→调拨→退货→报损给建议并估算金额"},
            {"name": "query_batch_trace", "label": "批次追溯", "description": "按批次号追溯入库单、当前库存分布与出库单"},
        ],
    },
    {
        "key": "master_agent",
        "label": "主数据专家",
        "role": "worker",
        "description": "商品分类/商品/仓库/库位/供应商/客户 的检索与新建",
        "tools": [
            {"name": "query_category_options", "label": "查询商品分类", "description": "检索分类层级与编码，确认父级与编码是否占用"},
            {"name": "create_category", "label": "新建商品分类", "description": "建分类（父级可给 id/编码/名称，编码可自动生成），同名同父与重码会被拒绝"},
            {"name": "query_goods_options", "label": "查询商品主数据", "description": "按名称/编码检索商品，拿 goodsId 建单用"},
            {"name": "query_location_options", "label": "查询库位主数据", "description": "按仓库/编码检索库位，拿 locationId 建单用"},
            {"name": "query_warehouse_options", "label": "查询仓库主数据", "description": "列出仓库与编码"},
            {"name": "query_supplier_options", "label": "查询供应商", "description": "按名称检索供应商，拿 supplierId 建单用"},
            {"name": "query_customer_options", "label": "查询客户", "description": "按名称检索客户，拿 customerId 建单用"},
        ],
    },
    {
        "key": "kb_agent",
        "label": "知识库专家",
        "role": "worker",
        "description": "流程/制度/规范类问答：向量检索知识库后给出带出处的回答",
        "tools": [
            {"name": "search_knowledge_base", "label": "检索知识库", "description": "向量检索 SOP/规范/接口契约，返回最相关原文片段与出处"},
        ],
    },
    {
        "key": "skill_stock_health_report",
        "label": "库存健康日报",
        "role": "skill",
        "description": (
            "库存体检报告：库存总量/可用量 + 低库存 + 超储 + 30 天临期 + 近 7 天出入库趋势，"
            "内部并行编排、不调 LLM"
        ),
        "tools": [
            {"name": "query_stock", "label": "库存汇总", "description": "技能内部并行调用：实时库存合计与可用量"},
            {"name": "query_low_stock", "label": "低库存", "description": "技能内部并行调用：低于安全库存下限的商品"},
            {"name": "query_over_stock", "label": "超储", "description": "技能内部并行调用：高于安全库存上限的商品"},
            {"name": "query_expiring_stock", "label": "临期", "description": "技能内部并行调用：30 天内到期批次"},
            {"name": "query_io_trend", "label": "近 7 天趋势", "description": "技能内部并行调用：按天出入库趋势"},
        ],
    },
    {
        "key": "skill_replenishment_plan",
        "label": "补货计划",
        "role": "skill",
        "description": "补货计划：低库存明细 + 历史供应商 + 建议补货量 + 是否已生成 AI 草稿，内部并行编排、不调 LLM",
        "tools": [
            {"name": "query_low_stock", "label": "低库存明细", "description": "技能内部并行调用：缺口最大的商品"},
            {"name": "suggest_replenishment", "label": "建议补货量", "description": "技能内部并行调用：按安全库存上限算补货量"},
            {"name": "supplier_history", "label": "历史供应商", "description": "技能内部查询：按历史入库单推断商品供应商"},
            {"name": "inbound_draft_status", "label": "草稿状态", "description": "技能内部查询：source=ai 且 status=0 的入库草稿"},
        ],
    },
    {
        "key": "skill_order_pipeline_review",
        "label": "单据流水线巡检",
        "role": "skill",
        "description": "单据巡检：各类型各状态单据数量 + 超过 N 天未审核的单据，内部并行编排、不调 LLM",
        "tools": [
            {"name": "query_order_status_dist", "label": "状态分布", "description": "技能内部并行调用：入/出库单各状态数量"},
            {"name": "query_inbound_orders", "label": "入库单明细", "description": "技能内部并行调用：定位超期未审核入库单"},
            {"name": "query_outbound_orders", "label": "出库单明细", "description": "技能内部并行调用：定位超期未审核出库单"},
            {"name": "query_other_orders", "label": "其他单据明细", "description": "技能内部并行调用：移库/调整/盘点/冻结单"},
        ],
    },
]

AGENT_BY_KEY: dict[str, dict[str, Any]] = {a["key"]: a for a in TEAM}


def get_team() -> list[dict[str, Any]]:
    return TEAM


def agent_label(key: str) -> str:
    return AGENT_BY_KEY.get(key, {}).get("label", key)


def agent_role(key: str) -> str:
    return AGENT_BY_KEY.get(key, {}).get("role", "worker")


def worker_keys() -> list[str]:
    """专家 key（不含主管与技能）。"""
    return [a["key"] for a in TEAM if a["role"] == "worker"]


def skill_keys() -> list[str]:
    return [a["key"] for a in TEAM if a["role"] == "skill"]


def tool_count() -> int:
    return sum(len(a["tools"]) for a in TEAM)
