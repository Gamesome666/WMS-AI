"""库存查询专家工具：query_stock / query_stock_flow / query_location_structure。"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from app.agent import references as refs
from app.core.db import json_text, q_page

MAX_ROWS = 50


def _like(keyword: str | None) -> str:
    return f"%{(keyword or '').strip()}%"


def _f(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def _stock_refs(items: list[dict[str, Any]], goods_limit: int = 2) -> list[dict[str, Any]]:
    """库存行的可跳转实体：商品档案 + 库位实时库存（供 references 事件用）。"""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        code = str(item.get("goodsCode") or "")
        if code and code not in seen and len(seen) < goods_limit:
            seen.add(code)
            out.append(refs.goods_ref(code, item.get("goodsName")))
    for item in items:
        if item.get("locationCode"):
            out.append(refs.stock_ref(item["locationCode"]))
            break
    return out


@tool
def query_stock(
    keyword: str = "",
    warehouse_id: int | None = None,
    goods_id: int | None = None,
    only_available: bool = False,
    limit: int = 20,
) -> str:
    """查询实时库存（库位级），返回库位、批次、在库量、冻结量与可用量。

    参数：
    - keyword: 模糊关键词，可匹配商品编码/商品名称/库位编码/批次号；留空表示不过滤。
    - warehouse_id: 仓库ID（1=中央仓，2=华东分仓）；留空表示全部仓库。
    - goods_id: 商品ID精确过滤；一般先用 keyword 查商品，拿到 id 再精确过滤。
    - only_available: 为 true 时只返回可用量 > 0 的库存行。
    - limit: 返回条数，1-50。

    返回 JSON：count 总条数、items 明细数组、sumAvailable 可用量合计、sumQuantity 在库量合计。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    sql = """
        SELECT s.id, w.warehouse_name, a.area_name, l.location_code,
               g.id AS goods_id, g.goods_code, g.goods_name, g.unit,
               s.batch_no, s.quantity, s.frozen_qty,
               (s.quantity - s.frozen_qty) AS available_qty,
               s.expiry_date, s.last_in_time, s.last_out_time
        FROM wms_stock s
        JOIN wms_goods g ON g.id = s.goods_id
        JOIN wms_warehouse w ON w.id = s.warehouse_id
        JOIN wms_area a ON a.id = s.area_id
        JOIN wms_location l ON l.id = s.location_id
        WHERE 1 = 1
    """
    params: dict[str, Any] = {}
    if warehouse_id:
        sql += " AND s.warehouse_id = :wh"
        params["wh"] = int(warehouse_id)
    if goods_id:
        sql += " AND s.goods_id = :gid"
        params["gid"] = int(goods_id)
    if (keyword or "").strip():
        sql += """ AND (g.goods_code LIKE :kw OR g.goods_name LIKE :kw
                        OR l.location_code LIKE :kw OR s.batch_no LIKE :kw)"""
        params["kw"] = _like(keyword)
    if only_available:
        sql += " AND (s.quantity - s.frozen_qty) > 0"
    sql += " ORDER BY s.quantity DESC, s.id LIMIT :lim"

    rows, truncated = q_page(sql, params, limit)
    items = [
        {
            "stockId": r["id"],
            "warehouseName": r["warehouse_name"],
            "areaName": r["area_name"],
            "locationCode": r["location_code"],
            "goodsId": r["goods_id"],
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "batchNo": r["batch_no"],
            "quantity": _f(r["quantity"]),
            "frozenQty": _f(r["frozen_qty"]),
            "availableQty": _f(r["available_qty"]),
            "expiryDate": r["expiry_date"],
            "lastInTime": r["last_in_time"],
            "lastOutTime": r["last_out_time"],
        }
        for r in rows
    ]
    payload = {
        "count": len(items),
        "sumQuantity": round(sum(i["quantity"] for i in items), 2),
        "sumAvailable": round(sum(i["availableQty"] for i in items), 2),
        "truncated": truncated,
        "items": items,
        "_refs": _stock_refs(items),
    }
    return json_text(payload)


@tool
def query_stock_flow(
    goods_id: int | None = None,
    keyword: str = "",
    biz_type: str = "",
    days: int = 7,
    limit: int = 20,
) -> str:
    """查询库存流水（出入库/移库/调整/盘点/冻结明细）。

    参数：
    - goods_id: 商品ID；留空表示全部商品。
    - keyword: 模糊关键词，匹配商品编码、商品名称、来源单号、库位编码。
    - biz_type: 业务类型，可选 in / out / transfer / adjust / check / freeze / unfreeze；留空表示全部。
    - days: 最近天数，1-90，默认 7。
    - limit: 返回条数，1-50。

    返回 JSON：count、items（含时间、业务类型、单号、库位、商品、changeQty 正增负减、前后数量、操作人）。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    days = max(1, min(int(days or 7), 90))
    sql = """
        SELECT f.id, f.create_time, f.biz_type, f.biz_order_no, f.batch_no,
               f.change_qty, f.before_qty, f.after_qty, f.operator, f.remark,
               w.warehouse_name, l.location_code,
               g.goods_code, g.goods_name, g.unit
        FROM wms_stock_flow f
        JOIN wms_goods g ON g.id = f.goods_id
        JOIN wms_warehouse w ON w.id = f.warehouse_id
        JOIN wms_location l ON l.id = f.location_id
        WHERE f.create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
    """
    params: dict[str, Any] = {"days": days}
    if goods_id:
        sql += " AND f.goods_id = :gid"
        params["gid"] = int(goods_id)
    if (biz_type or "").strip():
        sql += " AND f.biz_type = :bt"
        params["bt"] = biz_type.strip()
    if (keyword or "").strip():
        sql += """ AND (g.goods_code LIKE :kw OR g.goods_name LIKE :kw
                        OR f.biz_order_no LIKE :kw OR l.location_code LIKE :kw)"""
        params["kw"] = _like(keyword)
    sql += " ORDER BY f.create_time DESC, f.id DESC LIMIT :lim"

    rows, truncated = q_page(sql, params, limit)
    items = [
        {
            "time": r["create_time"],
            "bizType": r["biz_type"],
            "bizOrderNo": r["biz_order_no"],
            "warehouseName": r["warehouse_name"],
            "locationCode": r["location_code"],
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "batchNo": r["batch_no"],
            "changeQty": _f(r["change_qty"]),
            "beforeQty": _f(r["before_qty"]),
            "afterQty": _f(r["after_qty"]),
            "operator": r["operator"],
            "remark": r["remark"],
        }
        for r in rows
    ]
    return json_text(
        {
            "count": len(items),
            "days": days,
            "truncated": truncated,
            "items": items,
            "_refs": (
                [refs.flow_ref(keyword, f"{keyword} 库存流水")] if (keyword or "").strip() else []
            )
            + [refs.goods_ref(i["goodsCode"], i["goodsName"]) for i in items[:2]],
        }
    )


@tool
def query_location_structure(warehouse_id: int | None = None, keyword: str = "", limit: int = 30) -> str:
    """查询库位结构：按仓库 + 库区统计库位数量、启用数量与被占用的库位数。

    参数：
    - warehouse_id: 仓库ID；留空表示全部仓库。
    - keyword: 模糊关键词，匹配仓库名称/库区名称/库区类型。
    - limit: 返回库区行数，1-50。

    返回 JSON：count、items（warehouseName、areaName、areaType、locationCount、enabledCount、occupiedCount、occupancyRate）。
    """
    limit = max(1, min(int(limit or 30), MAX_ROWS))
    sql = """
        SELECT w.warehouse_name, a.id AS area_id, a.area_name, a.area_type,
               COUNT(DISTINCT l.id) AS location_count,
               COUNT(DISTINCT CASE WHEN l.status = 1 THEN l.id END) AS enabled_count,
               COALESCE(o.occupied_count, 0) AS occupied_count
        FROM wms_area a
        JOIN wms_warehouse w ON w.id = a.warehouse_id
        LEFT JOIN wms_location l ON l.area_id = a.id AND l.del_flag = 0
        LEFT JOIN (
            SELECT area_id, COUNT(DISTINCT location_id) AS occupied_count
            FROM wms_stock WHERE quantity > 0 GROUP BY area_id
        ) o ON o.area_id = a.id
        WHERE a.del_flag = 0 AND w.del_flag = 0
    """
    params: dict[str, Any] = {}
    if warehouse_id:
        sql += " AND a.warehouse_id = :wh"
        params["wh"] = int(warehouse_id)
    if (keyword or "").strip():
        sql += " AND (w.warehouse_name LIKE :kw OR a.area_name LIKE :kw OR a.area_type LIKE :kw)"
        params["kw"] = _like(keyword)
    sql += """ GROUP BY w.id, w.warehouse_name, a.id, a.area_name, a.area_type, o.occupied_count
               ORDER BY w.id, a.id LIMIT :lim"""

    rows, truncated = q_page(sql, params, limit)
    items = []
    for r in rows:
        total = int(r["location_count"] or 0)
        occupied = int(r["occupied_count"] or 0)
        items.append(
            {
                "warehouseName": r["warehouse_name"],
                "areaName": r["area_name"],
                "areaType": r["area_type"],
                "locationCount": total,
                "enabledCount": int(r["enabled_count"] or 0),
                "occupiedCount": occupied,
                "occupancyRate": round(occupied / total * 100, 1) if total else 0.0,
            }
        )
    return json_text(
        {
            "count": len(items),
            "truncated": truncated,
            "items": items,
            "_refs": [
                {
                    "type": "location",
                    "label": f"库区 {i['areaName']} 库位",
                    "path": "/base/location",
                    "query": {"keyword": i["areaName"]},
                }
                for i in items[:2]
            ],
        }
    )


STOCK_TOOLS = [query_stock, query_stock_flow, query_location_structure]
STOCK_TOOL_MAP = {t.name: t for t in STOCK_TOOLS}
