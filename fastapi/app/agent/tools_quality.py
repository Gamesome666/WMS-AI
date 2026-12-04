"""效期与质检专家（quality_agent）工具。

口径：
- 冻结单：wms_freeze_order（status 1 冻结中 / 2 已解冻），冻结天数 = DATEDIFF(NOW(), create_time)
- 效期风险分层：已过期（days_left < 0）/ ≤7 天 / ≤15 天 / ≤30 天
- 库存金额 = quantity * goods.purchase_price
- 处置优先级：促销 → 调拨 → 退货 → 报损（已过期批次只能退货/报损）
- 批次追溯：入库单 → 当前库存分布 → 出库单（附带库存流水）
"""

from __future__ import annotations

from datetime import date
from typing import Any

from langchain_core.tools import tool

from app.agent import references as refs
from app.core.db import json_text, q_all, q_page

MAX_ROWS = 50
_STATUS_NAME = {0: "草稿", 1: "待审核", 2: "已完成", 3: "已作废"}
_FREEZE_STATUS = {1: "冻结中", 2: "已解冻"}
_BUCKETS: tuple[tuple[str, str, int, int], ...] = (
    ("expired", "已过期", -9999, -1),
    ("d7", "≤7天", 0, 7),
    ("d15", "≤15天", 8, 15),
    ("d30", "≤30天", 16, 30),
)


def _f(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def _wh(warehouse_id: int | None) -> int | None:
    return int(warehouse_id) if warehouse_id else None


def _bucket_of(days_left: int | None) -> str:
    if days_left is None:
        return "unknown"
    if days_left < 0:
        return "expired"
    if days_left <= 7:
        return "d7"
    if days_left <= 15:
        return "d15"
    if days_left <= 30:
        return "d30"
    return "safe"


# --------------------------------------------------------------------------- #
# 1) 冻结单查询
# --------------------------------------------------------------------------- #
@tool
def query_freeze_orders(
    status: int | None = None,
    days: int = 90,
    warehouse_id: int | None = None,
    limit: int = 20,
) -> str:
    """查询冻结单（谁被冻、冻了多少、为什么冻、冻了多久）。

    参数：
    - status: 状态过滤：1 冻结中、2 已解冻；留空表示全部。
    - days: 最近天数，1-365，默认 90。
    - warehouse_id: 仓库ID；留空表示全部仓库。
    - limit: 返回条数，1-50，按创建时间倒序。

    返回 JSON：count、sumFreezeQty、sumAmount、items（orderNo、status、statusName、goodsCode、
    goodsName、batchNo、locationCode、warehouseName、freezeQty、amount、reason、frozenDays、
    creator、unfreezeBy、createTime）。
    """
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    days = max(1, min(int(days or 90), 365))
    sql = """
        SELECT f.order_no, f.status, f.freeze_qty, f.batch_no, f.reason, f.creator,
               f.unfreeze_by, f.unfreeze_time, f.create_time,
               DATEDIFF(NOW(), f.create_time) AS frozen_days,
               w.warehouse_name, l.location_code,
               g.goods_code, g.goods_name, g.unit, g.purchase_price
        FROM wms_freeze_order f
        JOIN wms_goods g ON g.id = f.goods_id
        JOIN wms_warehouse w ON w.id = f.warehouse_id
        JOIN wms_location l ON l.id = f.location_id
        WHERE f.del_flag = 0
          AND f.create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
          AND (:wh IS NULL OR f.warehouse_id = :wh)
          AND (:st IS NULL OR f.status = :st)
        ORDER BY f.create_time DESC, f.id DESC
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"days": days, "wh": _wh(warehouse_id), "st": status}, limit)

    items: list[dict[str, Any]] = []
    for r in rows:
        qty = _f(r["freeze_qty"])
        price = _f(r["purchase_price"])
        items.append(
            {
                "orderNo": r["order_no"],
                "status": int(r["status"]),
                "statusName": _FREEZE_STATUS.get(int(r["status"]), "未知"),
                "goodsCode": r["goods_code"],
                "goodsName": r["goods_name"],
                "unit": r["unit"],
                "batchNo": r["batch_no"],
                "locationCode": r["location_code"],
                "warehouseName": r["warehouse_name"],
                "freezeQty": qty,
                "amount": round(qty * price, 2),
                "reason": r["reason"],
                "frozenDays": int(r["frozen_days"] or 0),
                "creator": r["creator"],
                "unfreezeBy": r["unfreeze_by"],
                "createTime": r["create_time"],
            }
        )

    active = [i for i in items if i["status"] == 1]
    refs_out = [refs.freeze_ref(i["orderNo"]) for i in items[:3]]
    if items:
        refs_out.append(refs.stock_ref(items[0]["locationCode"]))
    return json_text(
        {
            "kind": "freeze_orders",
            "count": len(items),
            "activeCount": len(active),
            "days": days,
            "sumFreezeQty": round(sum(i["freezeQty"] for i in active), 2),
            "sumAmount": round(sum(i["amount"] for i in active), 2),
            "truncated": truncated,
            "items": items,
            "_refs": refs_out,
        }
    )


# --------------------------------------------------------------------------- #
# 2) 效期风险分层
# --------------------------------------------------------------------------- #
@tool
def query_expiry_risk(warehouse_id: int | None = None, days: int = 30, limit: int = 30) -> str:
    """按效期风险分层查询库存：已过期 / ≤7 天 / ≤15 天 / ≤30 天。

    参数：
    - warehouse_id: 仓库ID；留空表示全部仓库。
    - days: 最大风险窗口，1-180，默认 30（含已过期批次）。
    - limit: 每个分层返回明细条数，1-20，默认 6（控制上下文长度）。

    返回 JSON：buckets（expired/d7/d15/d30 各自的 count、qty、amount 与 items）、
    items（已过期 + 7 天内的高危批次平铺）、sumQty、sumAmount。
    """
    per_bucket = max(1, min(int(limit or 6), 20))
    days = max(1, min(int(days or 30), 180))

    sql = """
        SELECT g.goods_code, g.goods_name, g.unit, g.purchase_price,
               s.batch_no, s.quantity, s.frozen_qty, s.expiry_date,
               DATEDIFF(s.expiry_date, CURDATE()) AS days_left,
               l.location_code, w.warehouse_name
        FROM wms_stock s
        JOIN wms_goods g ON g.id = s.goods_id
        JOIN wms_location l ON l.id = s.location_id
        JOIN wms_warehouse w ON w.id = s.warehouse_id
        WHERE s.expiry_date IS NOT NULL AND s.quantity > 0
          AND DATEDIFF(s.expiry_date, CURDATE()) <= :days
          AND (:wh IS NULL OR s.warehouse_id = :wh)
        ORDER BY days_left ASC, s.quantity DESC
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"days": days, "wh": _wh(warehouse_id)}, MAX_ROWS)

    buckets: dict[str, dict[str, Any]] = {
        key: {"label": label, "count": 0, "qty": 0.0, "amount": 0.0, "items": []}
        for key, label, _lo, _hi in _BUCKETS
    }
    for r in rows:
        days_left = int(r["days_left"]) if r["days_left"] is not None else None
        key = _bucket_of(days_left)
        bucket = buckets.get(key)
        if bucket is None:
            continue
        qty = _f(r["quantity"])
        amount = round(qty * _f(r["purchase_price"]), 2)
        bucket["count"] += 1
        bucket["qty"] = round(bucket["qty"] + qty, 2)
        bucket["amount"] = round(bucket["amount"] + amount, 2)
        if len(bucket["items"]) < per_bucket:
            bucket["items"].append(
                {
                    "goodsCode": r["goods_code"],
                    "goodsName": r["goods_name"],
                    "unit": r["unit"],
                    "batchNo": r["batch_no"],
                    "locationCode": r["location_code"],
                    "warehouseName": r["warehouse_name"],
                    "quantity": qty,
                    "frozenQty": _f(r["frozen_qty"]),
                    "expiryDate": r["expiry_date"],
                    "daysLeft": days_left,
                    "amount": amount,
                }
            )

    urgent = [i for key in ("expired", "d7") for i in buckets[key]["items"]]
    payload: dict[str, Any] = {
        "kind": "expiry_risk",
        "asOf": date.today().isoformat(),
        "days": days,
        "buckets": buckets,
        "counts": {key: buckets[key]["count"] for key in buckets},
        "items": urgent[:per_bucket],
        "sumQty": round(sum(b["qty"] for b in buckets.values()), 2),
        "sumAmount": round(sum(b["amount"] for b in buckets.values()), 2),
        "truncated": truncated,
        "_refs": [refs.alert_ref("expiring")]
        + [refs.goods_ref(i["goodsCode"], i["goodsName"]) for i in urgent[:2]]
        + [refs.stock_ref(i["locationCode"]) for i in urgent[:1]],
    }
    return json_text(payload)


# --------------------------------------------------------------------------- #
# 3) 处置建议（促销 → 调拨 → 退货 → 报损）
# --------------------------------------------------------------------------- #
def _other_warehouse_capacity(source_wh: int | None) -> list[dict[str, Any]]:
    sql = """
        SELECT w.id AS warehouse_id, w.warehouse_name,
               COALESCE(SUM(l.max_capacity), 0) AS total_capacity,
               COALESCE(SUM(o.qty), 0) AS used_qty
        FROM wms_warehouse w
        JOIN wms_location l ON l.warehouse_id = w.id AND l.del_flag = 0 AND l.max_capacity > 0
        LEFT JOIN (
            SELECT location_id, SUM(quantity) AS qty FROM wms_stock GROUP BY location_id
        ) o ON o.location_id = l.id
        WHERE w.del_flag = 0 AND w.status = 1
          AND (:wh IS NULL OR w.id <> :wh)
        GROUP BY w.id, w.warehouse_name
        ORDER BY (COALESCE(SUM(l.max_capacity), 0) - COALESCE(SUM(o.qty), 0)) DESC
        LIMIT 3
    """
    rows = q_all(sql, {"wh": source_wh})
    out = []
    for r in rows:
        capacity = _f(r["total_capacity"])
        used = _f(r["used_qty"])
        out.append(
            {
                "warehouseId": int(r["warehouse_id"]),
                "warehouseName": r["warehouse_name"],
                "remainingCapacity": round(max(capacity - used, 0), 2),
            }
        )
    return out


@tool
def suggest_disposal(warehouse_id: int | None = None, days: int = 30, limit: int = 10) -> str:
    """对临期/过期批次给出处置建议：促销 → 调拨 → 退货 → 报损，并估算库存金额。

    参数：
    - warehouse_id: 仓库ID；留空表示全部仓库。
    - days: 只看 N 天内到期（含已过期）的批次，1-180，默认 30。
    - limit: 返回批次数，1-20，默认 10，按剩余天数从少到多。

    返回 JSON：count、sumQty、sumAmount、actionSummary（各处置动作对应批次/数量/金额）、
    items（goodsCode、goodsName、batchNo、locationCode、quantity、daysLeft、expiryDate、amount、
    primaryAction、actions、transferTarget、reason）。
    """
    limit = max(1, min(int(limit or 10), 20))
    days = max(1, min(int(days or 30), 180))
    wh = _wh(warehouse_id)

    sql = """
        SELECT g.goods_code, g.goods_name, g.unit, g.purchase_price,
               s.batch_no, s.quantity, s.frozen_qty, s.expiry_date,
               DATEDIFF(s.expiry_date, CURDATE()) AS days_left,
               l.location_code, w.warehouse_name, s.warehouse_id
        FROM wms_stock s
        JOIN wms_goods g ON g.id = s.goods_id
        JOIN wms_location l ON l.id = s.location_id
        JOIN wms_warehouse w ON w.id = s.warehouse_id
        WHERE s.expiry_date IS NOT NULL AND s.quantity > 0
          AND DATEDIFF(s.expiry_date, CURDATE()) <= :days
          AND (:wh IS NULL OR s.warehouse_id = :wh)
        ORDER BY days_left ASC, s.quantity DESC
        LIMIT :lim
    """
    rows, truncated = q_page(sql, {"days": days, "wh": wh}, limit)
    targets = _other_warehouse_capacity(wh)

    items: list[dict[str, Any]] = []
    summary: dict[str, dict[str, Any]] = {}

    for r in rows:
        days_left = int(r["days_left"]) if r["days_left"] is not None else 0
        qty = _f(r["quantity"])
        amount = round(qty * _f(r["purchase_price"]), 2)
        source_wh = int(r["warehouse_id"])

        # 促销 → 调拨 → 退货 → 报损，按顺序取第一个可行动作作为首选
        promo_ok = days_left >= 1
        target = next(
            (
                t
                for t in targets
                if t["warehouseId"] != source_wh and t["remainingCapacity"] >= qty
            ),
            None,
        )
        transfer_ok = days_left >= 1 and target is not None
        return_ok = bool(str(r["batch_no"] or "").strip())

        actions = [
            {"action": "促销", "feasible": promo_ok, "note": "临期专区/折扣出清，越快越好"},
            {
                "action": "调拨",
                "feasible": transfer_ok,
                "note": f"调往 {target['warehouseName']}（剩余容量 {target['remainingCapacity']:g}）"
                if target
                else "其他仓库剩余容量不足",
            },
            {"action": "退货", "feasible": return_ok, "note": "按批次号联系供应商退货/换货"},
            {"action": "报损", "feasible": True, "note": "已过期且无法退货时的最后手段"},
        ]
        primary = next((a["action"] for a in actions if a["feasible"]), "报损")

        if days_left < 0:
            reason = f"已过期 {abs(days_left)} 天，不可销售：优先退货，退不掉再报损"
        elif days_left <= 3:
            reason = f"仅剩 {days_left} 天，促销窗口过短：一边加急促销，一边准备调拨/退货"
        else:
            reason = f"剩 {days_left} 天，先促销出清；量太大就调拨分流"

        items.append(
            {
                "goodsCode": r["goods_code"],
                "goodsName": r["goods_name"],
                "unit": r["unit"],
                "batchNo": r["batch_no"],
                "locationCode": r["location_code"],
                "warehouseName": r["warehouse_name"],
                "quantity": qty,
                "daysLeft": days_left,
                "expiryDate": r["expiry_date"],
                "amount": amount,
                "primaryAction": primary,
                "transferTarget": target["warehouseName"] if (target and transfer_ok) else None,
                "reason": reason,
                "actions": actions,
            }
        )

        slot = summary.setdefault(primary, {"count": 0, "qty": 0.0, "amount": 0.0})
        slot["count"] += 1
        slot["qty"] = round(slot["qty"] + qty, 2)
        slot["amount"] = round(slot["amount"] + amount, 2)

    return json_text(
        {
            "kind": "disposal_suggestion",
            "warehouseId": wh,
            "days": days,
            "count": len(items),
            "sumQty": round(sum(i["quantity"] for i in items), 2),
            "sumAmount": round(sum(i["amount"] for i in items), 2),
            "actionSummary": summary,
            "transferTargets": targets,
            "truncated": truncated,
            "items": items,
            "_refs": [refs.alert_ref("expiring")]
            + [refs.goods_ref(i["goodsCode"], i["goodsName"]) for i in items[:2]]
            + ([refs.stock_ref(items[0]["locationCode"])] if items else []),
        }
    )


# --------------------------------------------------------------------------- #
# 4) 批次追溯
# --------------------------------------------------------------------------- #
@tool
def query_batch_trace(batch_no: str, limit: int = 10) -> str:
    """按批次号追溯：入库单 → 当前库存分布 → 出库单（附带库存流水）。

    参数：
    - batch_no: 批次号（精确匹配，如 BAG-001 / MILK-01）。
    - limit: 每个环节返回条数，1-20，默认 10。

    返回 JSON：batchNo、traceable、inbound（count/items：orderNo、statusName、supplierName、
    warehouseName、quantity、createTime）、stock（count/sumQuantity/items：locationCode、
    warehouseName、quantity、availableQty、expiryDate、daysLeft）、outbound（count/items）、
    flows（count/items：bizType、bizOrderNo、changeQty、createTime）、summary 一句话结论。
    """
    limit = max(1, min(int(limit or 10), 20))
    batch = (batch_no or "").strip()
    if not batch:
        return json_text({"ok": False, "message": "请提供批次号"})

    inbound_rows, _ = q_page(
        """
        SELECT o.order_no, o.status, o.order_type, o.create_time,
               w.warehouse_name, s.supplier_name, d.quantity, d.expiry_date,
               g.goods_code, g.goods_name, g.unit
        FROM wms_inbound_detail d
        JOIN wms_inbound_order o ON o.id = d.order_id AND o.del_flag = 0
        LEFT JOIN wms_goods g ON g.id = d.goods_id
        LEFT JOIN wms_warehouse w ON w.id = o.warehouse_id
        LEFT JOIN wms_supplier s ON s.id = o.supplier_id
        WHERE d.batch_no = :bn
        ORDER BY o.create_time DESC, o.id DESC
        LIMIT :lim
        """,
        {"bn": batch},
        limit,
    )
    stock_rows, _ = q_page(
        """
        SELECT s.quantity, s.frozen_qty, s.expiry_date, s.last_in_time, s.last_out_time,
               DATEDIFF(s.expiry_date, CURDATE()) AS days_left,
               l.location_code, w.warehouse_name,
               g.goods_code, g.goods_name, g.unit
        FROM wms_stock s
        JOIN wms_goods g ON g.id = s.goods_id
        JOIN wms_location l ON l.id = s.location_id
        JOIN wms_warehouse w ON w.id = s.warehouse_id
        WHERE s.batch_no = :bn
        ORDER BY s.quantity DESC
        LIMIT :lim
        """,
        {"bn": batch},
        limit,
    )
    outbound_rows, _ = q_page(
        """
        SELECT o.order_no, o.status, o.create_time, c.customer_name,
               d.quantity, l.location_code, w.warehouse_name
        FROM wms_outbound_detail d
        JOIN wms_outbound_order o ON o.id = d.order_id AND o.del_flag = 0
        LEFT JOIN wms_customer c ON c.id = o.customer_id
        LEFT JOIN wms_location l ON l.id = d.location_id
        LEFT JOIN wms_warehouse w ON w.id = o.warehouse_id
        WHERE d.batch_no = :bn
        ORDER BY o.create_time DESC, o.id DESC
        LIMIT :lim
        """,
        {"bn": batch},
        limit,
    )
    flow_rows, _ = q_page(
        """
        SELECT f.biz_type, f.biz_order_no, f.change_qty, f.create_time, l.location_code
        FROM wms_stock_flow f
        LEFT JOIN wms_location l ON l.id = f.location_id
        WHERE f.batch_no = :bn
        ORDER BY f.create_time DESC, f.id DESC
        LIMIT :lim
        """,
        {"bn": batch},
        limit,
    )

    inbound = [
        {
            "orderNo": r["order_no"],
            "status": int(r["status"]),
            "statusName": _STATUS_NAME.get(int(r["status"]), "未知"),
            "orderType": r["order_type"],
            "warehouseName": r["warehouse_name"],
            "supplierName": r["supplier_name"],
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "quantity": _f(r["quantity"]),
            "expiryDate": r["expiry_date"],
            "createTime": r["create_time"],
        }
        for r in inbound_rows
    ]
    stock = [
        {
            "locationCode": r["location_code"],
            "warehouseName": r["warehouse_name"],
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "quantity": _f(r["quantity"]),
            "frozenQty": _f(r["frozen_qty"]),
            "availableQty": round(_f(r["quantity"]) - _f(r["frozen_qty"]), 2),
            "expiryDate": r["expiry_date"],
            "daysLeft": int(r["days_left"]) if r["days_left"] is not None else None,
            "lastInTime": r["last_in_time"],
            "lastOutTime": r["last_out_time"],
        }
        for r in stock_rows
    ]
    outbound = [
        {
            "orderNo": r["order_no"],
            "status": int(r["status"]),
            "statusName": _STATUS_NAME.get(int(r["status"]), "未知"),
            "customerName": r["customer_name"],
            "warehouseName": r["warehouse_name"],
            "locationCode": r["location_code"],
            "quantity": _f(r["quantity"]),
            "createTime": r["create_time"],
        }
        for r in outbound_rows
    ]
    flows = [
        {
            "bizType": r["biz_type"],
            "bizOrderNo": r["biz_order_no"],
            "locationCode": r["location_code"],
            "changeQty": _f(r["change_qty"]),
            "createTime": r["create_time"],
        }
        for r in flow_rows
    ]

    in_qty = round(sum(i["quantity"] for i in inbound), 2)
    out_qty = round(sum(i["quantity"] for i in outbound), 2)
    stock_qty = round(sum(i["quantity"] for i in stock), 2)
    traceable = bool(inbound or stock or outbound)
    summary = (
        f"批次 {batch}：入库 {in_qty:g}、出库 {out_qty:g}、当前在库 {stock_qty:g}，"
        f"分布于 {len(stock)} 个库位。"
        if traceable
        else f"未找到批次 {batch} 的任何入库/库存/出库记录。"
    )

    return json_text(
        {
            "kind": "batch_trace",
            "batchNo": batch,
            "traceable": traceable,
            "summary": summary,
            "inbound": {"count": len(inbound), "items": inbound[:5]},
            "stock": {"count": len(stock), "sumQuantity": stock_qty, "items": stock[:5]},
            "outbound": {"count": len(outbound), "items": outbound[:5]},
            "flows": {"count": len(flows), "items": flows[:3]},
            "_refs": [refs.flow_ref(batch, f"批次 {batch} 库存流水")]
            + [refs.inbound_ref(i["orderNo"]) for i in inbound[:2]]
            + [refs.stock_ref(i["locationCode"]) for i in stock[:1]],
        }
    )


QUALITY_TOOLS = [query_freeze_orders, query_expiry_risk, suggest_disposal, query_batch_trace]
QUALITY_TOOL_MAP = {t.name: t for t in QUALITY_TOOLS}
