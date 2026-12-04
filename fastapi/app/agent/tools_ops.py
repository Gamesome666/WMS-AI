"""库位与作业专家（ops_agent）工具。

口径：
- 库位占用率 = SUM(stock.quantity) / location.max_capacity * 100（capacity<=0 视为 0）
- 超载 = 占用率 > 100%；紧张 = 85%~100%；空闲 = 无任何库存
- 上架建议：同商品已有库位 > 同分类库位 > 剩余容量大的空闲库位（剩余容量 ≥ 待上架数量）
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from app.agent import references as refs
from app.core.db import json_text, q_all, q_page

MAX_ROWS = 50

_OVERLOAD = 100.0
_TIGHT = 85.0


def _f(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def _like(keyword: str | None) -> str:
    return f"%{(keyword or '').strip()}%"


def _wh(warehouse_id: int | None) -> int | None:
    return int(warehouse_id) if warehouse_id else None


def _rate_status(rate: float, qty: float) -> str:
    if qty <= 0:
        return "空闲"
    if rate > _OVERLOAD:
        return "超载"
    if rate >= _TIGHT:
        return "紧张"
    return "正常"


# --------------------------------------------------------------------------- #
# 1) 库位占用率（超载 / 空闲 top N）
# --------------------------------------------------------------------------- #
_LOC_AGG = """
    SELECT location_id, SUM(quantity) AS qty, SUM(frozen_qty) AS frozen_qty,
           COUNT(DISTINCT goods_id) AS sku_cnt
    FROM wms_stock
    GROUP BY location_id
"""


@tool
def query_location_utilization(
    warehouse_id: int | None = None,
    min_rate: float | None = None,
    max_rate: float | None = None,
    limit: int = 20,
) -> str:
    """查询库位占用率：按「SUM(库存数量) / 库位容量上限」排序，找出超载库位与空闲库位。

    参数：
    - warehouse_id: 仓库ID（1=中央仓，2=华东分仓）；留空表示全部仓库。
    - min_rate: 只看占用率 ≥ 该百分比（0-500），用于筛超载，如 90。
    - max_rate: 只看占用率 ≤ 该百分比，用于筛空闲，如 20。
    - limit: 返回条数，1-50，按占用率从高到低。

    返回 JSON：count、items（warehouseName、areaName、locationCode、maxCapacity、usedQty、
    remainingCapacity、frozenQty、skuCount、utilizationRate、usageStatus）、
    overloadedCount、idleCount、sumCapacity、sumUsedQty、avgRate。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    sql = f"""
        SELECT w.warehouse_name, a.area_name, a.area_type, l.id AS location_id,
               l.location_code, l.location_type, l.max_capacity,
               COALESCE(o.qty, 0) AS used_qty,
               COALESCE(o.frozen_qty, 0) AS frozen_qty,
               COALESCE(o.sku_cnt, 0) AS sku_cnt,
               CASE WHEN l.max_capacity > 0
                    THEN COALESCE(o.qty, 0) / l.max_capacity * 100 ELSE 0 END AS rate
        FROM wms_location l
        JOIN wms_warehouse w ON w.id = l.warehouse_id AND w.del_flag = 0
        JOIN wms_area a ON a.id = l.area_id AND a.del_flag = 0
        LEFT JOIN ({_LOC_AGG}) o ON o.location_id = l.id
        WHERE l.del_flag = 0 AND l.status = 1
          AND (:wh IS NULL OR l.warehouse_id = :wh)
          AND (:min_rate IS NULL OR (CASE WHEN l.max_capacity > 0
                THEN COALESCE(o.qty, 0) / l.max_capacity * 100 ELSE 0 END) >= :min_rate)
          AND (:max_rate IS NULL OR (CASE WHEN l.max_capacity > 0
                THEN COALESCE(o.qty, 0) / l.max_capacity * 100 ELSE 0 END) <= :max_rate)
        ORDER BY rate DESC, l.location_code
        LIMIT :lim
    """
    rows, truncated = q_page(
        sql,
        {"wh": _wh(warehouse_id), "min_rate": min_rate, "max_rate": max_rate},
        limit,
    )

    items: list[dict[str, Any]] = []
    for r in rows:
        capacity = _f(r["max_capacity"])
        used = _f(r["used_qty"])
        rate = round(_f(r["rate"]), 1)
        items.append(
            {
                "warehouseName": r["warehouse_name"],
                "areaName": r["area_name"],
                "areaType": r["area_type"],
                "locationCode": r["location_code"],
                "locationType": r["location_type"],
                "maxCapacity": capacity,
                "usedQty": used,
                "remainingCapacity": round(max(capacity - used, 0), 2),
                "frozenQty": _f(r["frozen_qty"]),
                "skuCount": int(r["sku_cnt"] or 0),
                "utilizationRate": rate,
                "usageStatus": _rate_status(rate, used),
            }
        )

    overloaded = [i for i in items if i["usageStatus"] == "超载"]
    idle = [i for i in items if i["usageStatus"] == "空闲"]
    sum_capacity = round(sum(i["maxCapacity"] for i in items), 2)
    sum_used = round(sum(i["usedQty"] for i in items), 2)
    avg_rate = round(sum_used / sum_capacity * 100, 1) if sum_capacity else 0.0

    payload: dict[str, Any] = {
        "kind": "location_utilization",
        "warehouseId": _wh(warehouse_id),
        "count": len(items),
        "scope": "统计口径为本次返回的库位行",
        "sumCapacity": sum_capacity,
        "sumUsedQty": sum_used,
        "avgRate": avg_rate,
        "overloadedCount": len(overloaded),
        "idleCount": len(idle),
        "truncated": truncated,
        "items": items,
        "_refs": [refs.board_ref("库位占用看板")]
        + [refs.location_ref(i["locationCode"]) for i in items[:3]],
    }
    return json_text(payload)


# --------------------------------------------------------------------------- #
# 2) 库区 / 库位维度库存分布
# --------------------------------------------------------------------------- #
@tool
def query_location_occupancy(
    warehouse_id: int | None = None,
    dim: str = "area",
    limit: int = 20,
) -> str:
    """查询库区或库位维度的库存分布（数量、SKU 数、占用率）。

    参数：
    - warehouse_id: 仓库ID；留空表示全部仓库。
    - dim: 维度，area（按库区汇总，默认）或 location（按库位明细）。
    - limit: 返回条数，1-50，按库存数量从大到小。

    返回 JSON：dim、count、totalQty、totalCapacity、items。area 维度含
    warehouseName/areaName/areaType/locationCount/occupiedLocations/totalCapacity/totalQty/
    skuCount/occupancyRate/locationUsageRate；location 维度含
    warehouseName/areaName/locationCode/maxCapacity/quantity/availableQty/skuCount/occupancyRate。
    """
    dim = (dim or "area").strip().lower()
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    wh = _wh(warehouse_id)

    if dim == "location":
        sql = f"""
            SELECT w.warehouse_name, a.area_name, a.area_type, l.location_code, l.max_capacity,
                   COALESCE(o.qty, 0) AS qty, COALESCE(o.frozen_qty, 0) AS frozen_qty,
                   COALESCE(o.sku_cnt, 0) AS sku_cnt
            FROM wms_location l
            JOIN wms_warehouse w ON w.id = l.warehouse_id AND w.del_flag = 0
            JOIN wms_area a ON a.id = l.area_id AND a.del_flag = 0
            LEFT JOIN ({_LOC_AGG}) o ON o.location_id = l.id
            WHERE l.del_flag = 0 AND (:wh IS NULL OR l.warehouse_id = :wh)
            ORDER BY qty DESC, l.location_code
            LIMIT :lim
        """
        rows, truncated = q_page(sql, {"wh": wh}, limit)
        items = []
        for r in rows:
            capacity = _f(r["max_capacity"])
            qty = _f(r["qty"])
            items.append(
                {
                    "warehouseName": r["warehouse_name"],
                    "areaName": r["area_name"],
                    "locationCode": r["location_code"],
                    "maxCapacity": capacity,
                    "quantity": qty,
                    "availableQty": round(qty - _f(r["frozen_qty"]), 2),
                    "skuCount": int(r["sku_cnt"] or 0),
                    "occupancyRate": round(qty / capacity * 100, 1) if capacity else 0.0,
                }
            )
        total_qty = round(sum(i["quantity"] for i in items), 2)
        total_capacity = round(sum(i["maxCapacity"] for i in items), 2)
        payload: dict[str, Any] = {
            "kind": "location_occupancy",
            "dim": "location",
            "warehouseId": wh,
            "count": len(items),
            "totalQty": total_qty,
            "totalCapacity": total_capacity,
            "truncated": truncated,
            "items": items,
            "_refs": [refs.board_ref("库位占用看板")]
            + [refs.location_ref(i["locationCode"]) for i in items[:3]],
        }
        return json_text(payload)

    sql = """
        SELECT w.warehouse_name, a.id AS area_id, a.area_name, a.area_type,
               COUNT(DISTINCT l.id) AS location_count,
               COALESCE(SUM(l.max_capacity), 0) AS total_capacity,
               COALESCE(o.qty, 0) AS total_qty,
               COALESCE(o.sku_cnt, 0) AS sku_cnt,
               COALESCE(o.occupied, 0) AS occupied_locations
        FROM wms_area a
        JOIN wms_warehouse w ON w.id = a.warehouse_id AND w.del_flag = 0
        LEFT JOIN wms_location l ON l.area_id = a.id AND l.del_flag = 0
        LEFT JOIN (
            SELECT area_id, SUM(quantity) AS qty, COUNT(DISTINCT goods_id) AS sku_cnt,
                   COUNT(DISTINCT CASE WHEN quantity > 0 THEN location_id END) AS occupied
            FROM wms_stock
            GROUP BY area_id
        ) o ON o.area_id = a.id
        WHERE a.del_flag = 0 AND (:wh IS NULL OR a.warehouse_id = :wh)
        GROUP BY w.id, w.warehouse_name, a.id, a.area_name, a.area_type,
                 o.qty, o.sku_cnt, o.occupied
        ORDER BY total_qty DESC, a.id
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"wh": wh}, limit)
    items = []
    for r in rows:
        capacity = _f(r["total_capacity"])
        qty = _f(r["total_qty"])
        locations = int(r["location_count"] or 0)
        occupied = int(r["occupied_locations"] or 0)
        items.append(
            {
                "warehouseName": r["warehouse_name"],
                "areaName": r["area_name"],
                "areaType": r["area_type"],
                "locationCount": locations,
                "occupiedLocations": occupied,
                "totalCapacity": capacity,
                "totalQty": qty,
                "skuCount": int(r["sku_cnt"] or 0),
                "occupancyRate": round(qty / capacity * 100, 1) if capacity else 0.0,
                "locationUsageRate": round(occupied / locations * 100, 1) if locations else 0.0,
            }
        )
    return json_text(
        {
            "kind": "location_occupancy",
            "dim": "area",
            "warehouseId": wh,
            "count": len(items),
            "totalQty": round(sum(i["totalQty"] for i in items), 2),
            "totalCapacity": round(sum(i["totalCapacity"] for i in items), 2),
            "truncated": truncated,
            "items": items,
            "_refs": [refs.board_ref("库区占用看板")]
            + [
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


# --------------------------------------------------------------------------- #
# 3) 上架库位建议
# --------------------------------------------------------------------------- #
@tool
def suggest_putaway(
    keyword: str,
    quantity: float = 0,
    warehouse_id: int | None = None,
    limit: int = 5,
) -> str:
    """给定商品与数量，按「同类商品已有库位 + 剩余容量」给出上架库位建议。

    参数：
    - keyword: 商品关键词（商品编码或名称，如 G10001 / 充电器）。
    - quantity: 待上架数量，默认 0（0 表示只按剩余容量排序，不校验是否放得下）。
    - warehouse_id: 仓库ID；留空表示全部仓库。
    - limit: 返回候选库位数，1-10，默认 5。

    返回 JSON：goods（命中商品）、quantity、candidates（locationCode、warehouseName、areaName、
    maxCapacity、usedQty、remainingCapacity、sameGoodsQty、sameCategoryQty、score、reason）、
    suggestion（一句话建议）。
    """
    limit = max(1, min(int(limit or 5), 10))
    need = max(float(quantity or 0), 0.0)
    wh = _wh(warehouse_id)

    goods_rows, _ = q_page(
        """
        SELECT g.id, g.goods_code, g.goods_name, g.unit, g.category_id,
               c.category_name, g.batch_managed, g.purchase_price
        FROM wms_goods g
        LEFT JOIN wms_category c ON c.id = g.category_id
        WHERE g.del_flag = 0 AND g.status = 1
          AND (g.goods_code LIKE :kw OR g.goods_name LIKE :kw)
        ORDER BY g.goods_code
        LIMIT :lim
        """,
        {"kw": _like(keyword)},
        3,
    )
    if not goods_rows:
        return json_text(
            {
                "ok": False,
                "message": f"未找到匹配「{keyword}」的商品，请用商品编码或名称关键词再试",
            }
        )

    goods = goods_rows[0]
    goods_id = int(goods["id"])
    category_id = int(goods["category_id"] or 0)

    sql = """
        SELECT w.warehouse_name, a.area_name, a.area_type, l.location_code, l.max_capacity,
               COALESCE(o.qty, 0) AS used_qty,
               COALESCE(o.same_goods_qty, 0) AS same_goods_qty,
               COALESCE(o.same_category_qty, 0) AS same_category_qty,
               COALESCE(o.sku_cnt, 0) AS sku_cnt
        FROM wms_location l
        JOIN wms_warehouse w ON w.id = l.warehouse_id AND w.del_flag = 0
        JOIN wms_area a ON a.id = l.area_id AND a.del_flag = 0
        LEFT JOIN (
            SELECT s.location_id,
                   SUM(s.quantity) AS qty,
                   SUM(CASE WHEN s.goods_id = :gid THEN s.quantity ELSE 0 END) AS same_goods_qty,
                   SUM(CASE WHEN g.category_id = :cid THEN s.quantity ELSE 0 END) AS same_category_qty,
                   COUNT(DISTINCT s.goods_id) AS sku_cnt
            FROM wms_stock s
            JOIN wms_goods g ON g.id = s.goods_id
            GROUP BY s.location_id
        ) o ON o.location_id = l.id
        WHERE l.del_flag = 0 AND l.status = 1 AND l.max_capacity > 0
          AND (:wh IS NULL OR l.warehouse_id = :wh)
          AND (l.max_capacity - COALESCE(o.qty, 0)) >= :qty
        ORDER BY CASE WHEN COALESCE(o.same_goods_qty, 0) > 0 THEN 0 ELSE 1 END,
                 CASE WHEN COALESCE(o.same_category_qty, 0) > 0 THEN 0 ELSE 1 END,
                 (l.max_capacity - COALESCE(o.qty, 0)) ASC,
                 l.location_code
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"gid": goods_id, "cid": category_id, "wh": wh, "qty": need}, limit)

    candidates: list[dict[str, Any]] = []
    for r in rows:
        capacity = _f(r["max_capacity"])
        used = _f(r["used_qty"])
        remaining = round(max(capacity - used, 0), 2)
        same_goods = _f(r["same_goods_qty"])
        same_category = _f(r["same_category_qty"])
        score = 0.0
        if same_goods > 0:
            score += 100
            reason = "该库位已有同商品库存，便于集中拣选"
        elif same_category > 0:
            score += 50
            reason = "同分类商品已在此库位，符合分类存放"
        else:
            reason = "空闲/异类库位，剩余容量充足"
        score += min(remaining / max(capacity, 1) * 20, 20)
        candidates.append(
            {
                "locationCode": r["location_code"],
                "warehouseName": r["warehouse_name"],
                "areaName": r["area_name"],
                "areaType": r["area_type"],
                "maxCapacity": capacity,
                "usedQty": used,
                "remainingCapacity": remaining,
                "sameGoodsQty": same_goods,
                "sameCategoryQty": same_category,
                "skuCount": int(r["sku_cnt"] or 0),
                "score": round(score, 1),
                "reason": reason,
            }
        )

    if candidates:
        best = candidates[0]
        suggestion = (
            f"建议上架到 {best['locationCode']}（{best['areaName']}，剩余容量 {best['remainingCapacity']:g}）；"
            f"{best['reason']}。"
        )
    else:
        suggestion = f"没有库位剩余容量 ≥ {need:g}，建议先做移库/调整或换一批库位。"

    return json_text(
        {
            "kind": "putaway_suggestion",
            "goods": {
                "goodsId": goods_id,
                "goodsCode": goods["goods_code"],
                "goodsName": goods["goods_name"],
                "unit": goods["unit"],
                "categoryId": category_id,
                "categoryName": goods["category_name"],
                "batchManaged": int(goods["batch_managed"] or 0),
            },
            "quantity": need,
            "warehouseId": wh,
            "count": len(candidates),
            "truncated": truncated,
            "suggestion": suggestion,
            "candidates": candidates,
            "_refs": [refs.goods_ref(goods["goods_code"], goods["goods_name"])]
            + [refs.location_ref(c["locationCode"]) for c in candidates[:2]],
        }
    )


OPS_TOOLS = [query_location_utilization, query_location_occupancy, suggest_putaway]
OPS_TOOL_MAP = {t.name: t for t in OPS_TOOLS}
