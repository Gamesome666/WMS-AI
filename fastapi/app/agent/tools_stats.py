"""统计分析专家工具：出入库趋势 / 库存结构 / 单据状态分布。"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from langchain_core.tools import tool

from app.agent import references as refs
from app.core.db import json_text, q_all, q_page

MAX_ROWS = 50
STATUS_NAME = {0: "草稿", 1: "待审核", 2: "已完成", 3: "已作废"}


def _f(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


@tool
def query_io_trend(days: int = 7, warehouse_id: int | None = None) -> str:
    """查询出入库趋势（按天统计入库量与出库量，无数据日期补 0）。

    参数：
    - days: 统计天数，1-90，默认 7（含今天）。
    - warehouse_id: 仓库ID；留空表示全部仓库。

    数据来源为 wms_stock_flow：biz_type='in' 计入入库量，biz_type='out' 的出库量取 -change_qty。
    返回 JSON：days、items（date、inboundQty、outboundQty、netQty）、sumInboundQty、sumOutboundQty。
    """
    days = max(1, min(int(days or 7), 90))
    sql = """
        SELECT DATE(f.create_time) AS d,
               SUM(CASE WHEN f.biz_type = 'in' THEN f.change_qty ELSE 0 END) AS inbound_qty,
               SUM(CASE WHEN f.biz_type = 'out' THEN -f.change_qty ELSE 0 END) AS outbound_qty
        FROM wms_stock_flow f
        WHERE f.create_time >= DATE_SUB(CURDATE(), INTERVAL :days DAY)
          AND (:wh IS NULL OR f.warehouse_id = :wh)
        GROUP BY DATE(f.create_time)
        ORDER BY d
    """
    rows = q_all(sql, {"days": days - 1, "wh": int(warehouse_id) if warehouse_id else None})
    bucket = {str(r["d"]): (_f(r["inbound_qty"]), _f(r["outbound_qty"])) for r in rows}

    today = date.today()
    items = []
    for offset in range(days - 1, -1, -1):
        day = (today - timedelta(days=offset)).isoformat()
        inbound, outbound = bucket.get(day, (0.0, 0.0))
        items.append(
            {
                "date": day,
                "inboundQty": inbound,
                "outboundQty": outbound,
                "netQty": round(inbound - outbound, 2),
            }
        )
    return json_text(
        {
            "days": days,
            "itemCount": len(items),
            "sumInboundQty": round(sum(i["inboundQty"] for i in items), 2),
            "sumOutboundQty": round(sum(i["outboundQty"] for i in items), 2),
            "items": items,
            "_refs": [refs.board_ref("出入库趋势看板")],
        }
    )


@tool
def query_stock_structure(dim: str = "category", warehouse_id: int | None = None, limit: int = 20) -> str:
    """查询库存结构：按商品分类或按仓库统计库存数量、金额与占比。

    参数：
    - dim: 统计维度，category（按商品分类，默认）或 warehouse（按仓库）。
    - warehouse_id: 仓库ID，仅 dim=category 时有效；留空表示全部仓库。
    - limit: 返回条数，1-50，按库存数量从大到小。

    返回 JSON：dim、items（name、goodsCount、qty、amount、qtyPercent）、totalQty、totalAmount。
    """
    dim = (dim or "category").strip().lower()
    limit = max(1, min(int(limit or 20), MAX_ROWS))

    if dim == "warehouse":
        sql = """
            SELECT w.warehouse_name AS name,
                   COUNT(DISTINCT s.goods_id) AS goods_count,
                   COALESCE(SUM(s.quantity), 0) AS qty,
                   COALESCE(SUM(s.quantity * g.purchase_price), 0) AS amount
            FROM wms_warehouse w
            LEFT JOIN wms_stock s ON s.warehouse_id = w.id
            LEFT JOIN wms_goods g ON g.id = s.goods_id AND g.del_flag = 0
            WHERE w.del_flag = 0
            GROUP BY w.id, w.warehouse_name
            ORDER BY qty DESC
            LIMIT :lim
        """
        rows, truncated = q_page(sql, {}, limit)
    else:
        dim = "category"
        sql = """
            SELECT c.category_name AS name,
                   COUNT(DISTINCT g.id) AS goods_count,
                   COALESCE(SUM(s.quantity), 0) AS qty,
                   COALESCE(SUM(s.quantity * g.purchase_price), 0) AS amount
            FROM wms_category c
            JOIN wms_goods g ON g.category_id = c.id AND g.del_flag = 0
            LEFT JOIN wms_stock s ON s.goods_id = g.id AND (:wh IS NULL OR s.warehouse_id = :wh)
            WHERE c.del_flag = 0
            GROUP BY c.id, c.category_name
            ORDER BY qty DESC
            LIMIT :lim
        """
        rows, truncated = q_page(sql, {"wh": int(warehouse_id) if warehouse_id else None}, limit)

    total_qty = round(sum(_f(r["qty"]) for r in rows), 2)
    total_amount = round(sum(_f(r["amount"]) for r in rows), 2)
    items = [
        {
            "name": r["name"],
            "goodsCount": int(r["goods_count"] or 0),
            "qty": _f(r["qty"]),
            "amount": _f(r["amount"]),
            "qtyPercent": round(_f(r["qty"]) / total_qty * 100, 1) if total_qty else 0.0,
        }
        for r in rows
    ]
    return json_text(
        {
            "dim": dim,
            "itemCount": len(items),
            "totalQty": total_qty,
            "totalAmount": total_amount,
            "truncated": truncated,
            "items": items,
            "_refs": [
                refs.board_ref("库存结构看板"),
                {"type": "stock", "label": "实时库存清单", "path": "/stock/list", "query": {}},
            ],
        }
    )


@tool
def query_order_status_dist(kind: str = "all", days: int = 30) -> str:
    """查询单据状态分布（入库单 / 出库单各状态数量）。

    参数：
    - kind: inbound（仅入库）、outbound（仅出库）、all（两者，默认）。
    - days: 统计最近天数，1-365，默认 30。

    返回 JSON：items（kind、status、statusName、count）、summary（按单据类型的总数）。
    """
    kind = (kind or "all").strip().lower()
    if kind not in ("inbound", "outbound", "all"):
        kind = "all"
    days = max(1, min(int(days or 30), 365))

    sql = """
        SELECT 'inbound' AS kind, status, COUNT(*) AS cnt
        FROM wms_inbound_order
        WHERE del_flag = 0 AND create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
        GROUP BY status
        UNION ALL
        SELECT 'outbound' AS kind, status, COUNT(*) AS cnt
        FROM wms_outbound_order
        WHERE del_flag = 0 AND create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
        GROUP BY status
    """
    rows = q_all(sql, {"days": days})
    summary = {"inbound": 0, "outbound": 0}
    items = []
    for r in rows:
        row_kind = str(r["kind"])
        if kind != "all" and row_kind != kind:
            continue
        cnt = int(r["cnt"] or 0)
        summary[row_kind] = summary.get(row_kind, 0) + cnt
        items.append(
            {
                "kind": row_kind,
                "status": int(r["status"]),
                "statusName": STATUS_NAME.get(int(r["status"]), "未知"),
                "count": cnt,
            }
        )
    items.sort(key=lambda x: (x["kind"], x["status"]))
    if kind == "inbound":
        summary.pop("outbound", None)
    elif kind == "outbound":
        summary.pop("inbound", None)
    return json_text(
        {
            "kind": kind,
            "days": days,
            "itemCount": len(items),
            "summary": summary,
            "items": items,
            "_refs": [refs.board_ref("单据状态看板")],
        }
    )


STATS_TOOLS = [query_io_trend, query_stock_structure, query_order_status_dist]
STATS_TOOL_MAP = {t.name: t for t in STATS_TOOLS}
