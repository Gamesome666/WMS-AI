r"""智能仓储 WMS 的 MCP Server（stdio）。

让外部 Agent / IDE（Claude Desktop、Cursor 等）直接复用本系统的仓储能力，
而不必再写一遍 SQL。与 HTTP 服务共享同一套工具实现与只读/草稿写边界。

启动（stdio，不会占用 8000）：
    .\.venv\Scripts\python.exe -m app.mcp_server

配置示例见仓库根目录 `fastapi/mcp.json`。
"""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.agent.tools_alert import query_low_stock
from app.agent.tools_order import create_inbound_draft, query_inbound_orders
from app.agent.tools_stock import query_stock

mcp = MCPServer("wms-warehouse")


def _invoke(tool: Any, **kwargs: Any) -> str:
    """调用 LangChain @tool 的底层函数（保持与 HTTP 侧完全一致的实现）。"""
    fn = getattr(tool, "func", None) or getattr(tool, "_run", None)
    if fn is None:  # 兜底：走 StructuredTool.invoke
        return tool.invoke(kwargs)
    return fn(**kwargs)


@mcp.tool()
def wms_query_stock(keyword: str = "", warehouse_id: int | None = None, limit: int = 20) -> str:
    """查询实时库存（只读）。

    Args:
        keyword: 商品名称/编码或库位编码关键字，可为空。
        warehouse_id: 仓库ID，留空表示全部仓库。
        limit: 返回条数上限，1-50。
    """
    return _invoke(query_stock, keyword=keyword, warehouse_id=warehouse_id, limit=limit)


@mcp.tool()
def wms_query_low_stock(warehouse_id: int | None = None, limit: int = 20) -> str:
    """查询低于安全库存下限的商品，含缺口与建议补货量（只读）。

    Args:
        warehouse_id: 仓库ID，留空表示全部仓库合并判断。
        limit: 返回条数上限，1-50。
    """
    return _invoke(query_low_stock, warehouse_id=warehouse_id, limit=limit)


@mcp.tool()
def wms_query_inbound_orders(
    status: int | None = None,
    order_no: str = "",
    warehouse_id: int | None = None,
    days: int = 30,
    limit: int = 20,
) -> str:
    """查询入库单（只读）。

    Args:
        status: 0草稿 1待审核 2已入库 3已作废；留空表示全部。
        order_no: 单号模糊匹配。
        warehouse_id: 仓库ID。
        days: 最近多少天。
        limit: 返回条数上限。
    """
    return _invoke(
        query_inbound_orders,
        status=status,
        order_no=order_no,
        warehouse_id=warehouse_id,
        days=days,
        limit=limit,
    )


@mcp.tool()
def wms_create_inbound_draft(
    warehouse_id: int,
    items_json: str,
    supplier_id: int | None = None,
    order_type: str = "purchase",
    remark: str = "",
) -> str:
    """创建入库草稿单（唯一写能力，status=0 且 source=ai，需人工审核才影响库存）。

    Args:
        warehouse_id: 目标仓库ID。
        items_json: 明细 JSON 数组字符串，元素形如
            {"goods_id":1,"location_id":1,"batch_no":"B240901","quantity":100,"price":89}
        supplier_id: 供应商ID，可空。
        order_type: purchase/return/other。
        remark: 备注。
    """
    # 校验 JSON 形状，避免把非法串带进写库路径
    try:
        parsed = json.loads(items_json)
    except json.JSONDecodeError as exc:  # noqa: TRY003
        return json.dumps({"error": f"items_json 不是合法 JSON: {exc}"}, ensure_ascii=False)
    if not isinstance(parsed, list) or not parsed:
        return json.dumps({"error": "items_json 必须是非空数组"}, ensure_ascii=False)
    return _invoke(
        create_inbound_draft,
        warehouse_id=warehouse_id,
        items=json.dumps(parsed, ensure_ascii=False),
        supplier_id=supplier_id,
        order_type=order_type,
        remark=remark,
    )


if __name__ == "__main__":
    mcp.run()
