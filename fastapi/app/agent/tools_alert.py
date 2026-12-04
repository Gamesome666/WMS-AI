"""预警分析专家工具：低库存 / 超储 / 临期 / 补货建议。

口径（契约第 8 章）：
- 低库存：SUM(quantity) < safety_stock_min
- 超储：SUM(quantity) > safety_stock_max 且 safety_stock_max > 0
- 临期：expiry_date 在 [今天, 今天+days] 且 quantity > 0
- 建议补货量：safety_stock_max - availableQty（向上取整，最小 0）
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from app.agent import references as refs
from app.core.db import json_text, q_page

MAX_ROWS = 50

_BASE_FROM = """
    FROM wms_goods g
    LEFT JOIN wms_stock s ON s.goods_id = g.id AND (:wh IS NULL OR s.warehouse_id = :wh)
    WHERE g.del_flag = 0 AND g.status = 1
"""

_GROUP_BY = " GROUP BY g.id, g.goods_code, g.goods_name, g.unit, g.safety_stock_min, g.safety_stock_max "


def _f(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def _wh(warehouse_id: int | None) -> int | None:
    return int(warehouse_id) if warehouse_id else None


@tool
def query_low_stock(warehouse_id: int | None = None, limit: int = 20) -> str:
    """查询低库存商品（在库总量低于安全库存下限）。

    参数：
    - warehouse_id: 仓库ID；留空表示全部仓库合并判断。
    - limit: 返回条数，1-50，按缺口从大到小。

    返回 JSON：count、items（goodsId、goodsCode、goodsName、unit、totalQty、availableQty、safetyStockMin、gap）。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    sql = f"""
        SELECT g.id AS goods_id, g.goods_code, g.goods_name, g.unit,
               COALESCE(SUM(s.quantity), 0) AS total_qty,
               COALESCE(SUM(s.quantity - s.frozen_qty), 0) AS available_qty,
               g.safety_stock_min,
               (g.safety_stock_min - COALESCE(SUM(s.quantity), 0)) AS gap
        {_BASE_FROM}
        {_GROUP_BY}
        HAVING COALESCE(SUM(s.quantity), 0) < g.safety_stock_min
        ORDER BY gap DESC
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"wh": _wh(warehouse_id)}, limit)
    items = [
        {
            "goodsId": r["goods_id"],
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "totalQty": _f(r["total_qty"]),
            "availableQty": _f(r["available_qty"]),
            "safetyStockMin": _f(r["safety_stock_min"]),
            "gap": _f(r["gap"]),
        }
        for r in rows
    ]
    return json_text(
        {
            "kind": "low_stock",
            "count": len(items),
            "truncated": truncated,
            "items": items,
            "_refs": [refs.alert_ref("low")]
            + [refs.goods_ref(i["goodsCode"], i["goodsName"]) for i in items[:2]],
        }
    )


@tool
def query_over_stock(warehouse_id: int | None = None, limit: int = 20) -> str:
    """查询超储商品（在库总量高于安全库存上限，且上限 > 0）。

    参数：
    - warehouse_id: 仓库ID；留空表示全部仓库合并判断。
    - limit: 返回条数，1-50，按超出量从大到小。

    返回 JSON：count、items（goodsId、goodsCode、goodsName、unit、totalQty、availableQty、safetyStockMax、excess）。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    sql = f"""
        SELECT g.id AS goods_id, g.goods_code, g.goods_name, g.unit,
               COALESCE(SUM(s.quantity), 0) AS total_qty,
               COALESCE(SUM(s.quantity - s.frozen_qty), 0) AS available_qty,
               g.safety_stock_max,
               (COALESCE(SUM(s.quantity), 0) - g.safety_stock_max) AS excess
        {_BASE_FROM} AND g.safety_stock_max > 0
        {_GROUP_BY}
        HAVING COALESCE(SUM(s.quantity), 0) > g.safety_stock_max
        ORDER BY excess DESC
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"wh": _wh(warehouse_id)}, limit)
    items = [
        {
            "goodsId": r["goods_id"],
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "totalQty": _f(r["total_qty"]),
            "availableQty": _f(r["available_qty"]),
            "safetyStockMax": _f(r["safety_stock_max"]),
            "excess": _f(r["excess"]),
        }
        for r in rows
    ]
    return json_text(
        {
            "kind": "over_stock",
            "count": len(items),
            "truncated": truncated,
            "items": items,
            "_refs": [refs.alert_ref("over")]
            + [refs.goods_ref(i["goodsCode"], i["goodsName"]) for i in items[:2]],
        }
    )


@tool
def query_expiring_stock(days: int = 30, warehouse_id: int | None = None, limit: int = 20) -> str:
    """查询临期库存（N 天内到期且仍有库存的批次）。

    参数：
    - days: 临期窗口天数，1-365，默认 30。
    - warehouse_id: 仓库ID；留空表示全部仓库。
    - limit: 返回条数，1-50，按剩余天数从少到多。

    返回 JSON：count、days、items（goodsCode、goodsName、batchNo、locationCode、warehouseName、quantity、expiryDate、daysLeft）。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    days = max(1, min(int(days or 30), 365))
    sql = """
        SELECT g.goods_code, g.goods_name, g.unit, s.batch_no, s.quantity, s.frozen_qty,
               s.expiry_date, DATEDIFF(s.expiry_date, CURDATE()) AS days_left,
               l.location_code, w.warehouse_name
        FROM wms_stock s
        JOIN wms_goods g ON g.id = s.goods_id
        JOIN wms_location l ON l.id = s.location_id
        JOIN wms_warehouse w ON w.id = s.warehouse_id
        WHERE s.expiry_date IS NOT NULL AND s.quantity > 0
          AND DATEDIFF(s.expiry_date, CURDATE()) BETWEEN 0 AND :days
          AND (:wh IS NULL OR s.warehouse_id = :wh)
        ORDER BY days_left ASC, s.quantity DESC
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"days": days, "wh": _wh(warehouse_id)}, limit)
    items = [
        {
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "batchNo": r["batch_no"],
            "locationCode": r["location_code"],
            "warehouseName": r["warehouse_name"],
            "quantity": _f(r["quantity"]),
            "frozenQty": _f(r["frozen_qty"]),
            "expiryDate": r["expiry_date"],
            "daysLeft": int(r["days_left"]) if r["days_left"] is not None else None,
        }
        for r in rows
    ]
    return json_text(
        {
            "kind": "expiring",
            "count": len(items),
            "days": days,
            "truncated": truncated,
            "items": items,
            "_refs": [refs.alert_ref("expiring")]
            + [refs.goods_ref(i["goodsCode"], i["goodsName"]) for i in items[:2]],
        }
    )


@tool
def suggest_replenishment(warehouse_id: int | None = None, limit: int = 20) -> str:
    """生成补货建议：对可用量低于安全库存下限的商品，计算建议补货量。

    参数：
    - warehouse_id: 仓库ID；留空表示全部仓库合并计算。
    - limit: 返回条数，1-50，按建议补货量从大到小。

    建议量 = CEIL(safety_stock_max - availableQty)，最小 0；availableQty = SUM(quantity - frozen_qty)。
    返回 JSON：count、items（goodsId、goodsCode、goodsName、unit、availableQty、safetyStockMin、safetyStockMax、suggestQty）。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    sql = f"""
        SELECT g.id AS goods_id, g.goods_code, g.goods_name, g.unit,
               COALESCE(SUM(s.quantity), 0) AS total_qty,
               COALESCE(SUM(s.quantity - s.frozen_qty), 0) AS available_qty,
               g.safety_stock_min, g.safety_stock_max,
               GREATEST(CEIL(g.safety_stock_max - COALESCE(SUM(s.quantity - s.frozen_qty), 0)), 0) AS suggest_qty
        {_BASE_FROM} AND g.safety_stock_max > 0
        {_GROUP_BY}
        HAVING suggest_qty > 0
           AND COALESCE(SUM(s.quantity - s.frozen_qty), 0) < g.safety_stock_min
        ORDER BY suggest_qty DESC
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"wh": _wh(warehouse_id)}, limit)
    items = [
        {
            "goodsId": r["goods_id"],
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "totalQty": _f(r["total_qty"]),
            "availableQty": _f(r["available_qty"]),
            "safetyStockMin": _f(r["safety_stock_min"]),
            "safetyStockMax": _f(r["safety_stock_max"]),
            "suggestQty": _f(r["suggest_qty"]),
        }
        for r in rows
    ]
    return json_text(
        {
            "kind": "replenishment",
            "count": len(items),
            "truncated": truncated,
            "items": items,
            "_refs": [refs.alert_ref("low")]
            + [refs.goods_ref(i["goodsCode"], i["goodsName"]) for i in items[:2]],
        }
    )


ALERT_TOOLS = [query_low_stock, query_over_stock, query_expiring_stock, suggest_replenishment]
ALERT_TOOL_MAP = {t.name: t for t in ALERT_TOOLS}
