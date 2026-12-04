"""复合技能（skill）：主管可直接调用的"能力包"。

设计约束（二期）：
1. 每个 skill 内部用 `asyncio.gather` **并行**调用多个底层数据工具，自己汇总成一句话结论；
2. **不调 LLM**（纯编排），所以耗时 ≈ 最慢的那个 SQL，几十毫秒级；
3. 返回紧凑 JSON 字符串，带 `_refs` 让主管/汇总阶段收集 references；
4. 单个底层工具失败不影响整体（`_call` 返回 {ok:false} 并把失败口径写进 `failed`）。

三个技能：
- `skill_stock_health_report`   库存健康日报
- `skill_replenishment_plan`    补货计划
- `skill_order_pipeline_review` 单据流水线巡检
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any, Awaitable, Callable

from langchain_core.tools import BaseTool

from app.agent import references as refs
from app.agent.tools_alert import (
    query_expiring_stock,
    query_low_stock,
    query_over_stock,
    suggest_replenishment,
)
from app.agent.tools_order import (
    query_inbound_orders,
    query_other_orders,
    query_outbound_orders,
)
from app.agent.tools_stats import query_io_trend, query_order_status_dist
from app.agent.tools_stock import query_stock
from app.core.db import json_text, q_all

_STATUS_NAME = {0: "草稿", 1: "待审核", 2: "已完成", 3: "已作废"}
_FREEZE_STATUS = {1: "冻结中", 2: "已解冻"}
_TIME_FMT = "%Y-%m-%d %H:%M:%S"


# --------------------------------------------------------------------------- #
# 底层工具调用：拿裸函数，丢线程池，异常隔离
# --------------------------------------------------------------------------- #
def _raw(tool_def: BaseTool) -> Callable[..., Any]:
    func = getattr(tool_def, "func", None)
    if func is None:  # pragma: no cover - 本项目工具都是同步函数
        raise RuntimeError(f"{tool_def.name} 没有同步实现")
    return func


async def _call(tool_def: BaseTool, **kwargs: Any) -> dict[str, Any]:
    """并行调用底层工具并解析 JSON；失败返回 {ok:False}，不抛异常。"""
    try:
        raw = await asyncio.to_thread(_raw(tool_def), **kwargs)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"{tool_def.name} 执行失败：{exc}"}
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(str(raw))
    except Exception:  # noqa: BLE001
        return {"ok": False, "message": f"{tool_def.name} 返回非 JSON"}
    return data if isinstance(data, dict) else {"items": data}


def _items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    items = payload.get("items")
    return items if isinstance(items, list) else []


def _f(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def _wh(warehouse_id: int | None) -> int | None:
    return int(warehouse_id) if warehouse_id else None


def _top(items: list[dict[str, Any]], keys: tuple[str, ...], limit: int) -> list[dict[str, Any]]:
    return [{k: item.get(k) for k in keys} for item in items[:limit]]


def _now() -> str:
    return datetime.now().strftime(_TIME_FMT)


# --------------------------------------------------------------------------- #
# 1) 库存健康日报
# --------------------------------------------------------------------------- #
async def skill_stock_health_report(warehouse_id: int | None = None, top: int = 5) -> str:
    """库存健康日报（技能）：并行汇总库存总量、低库存、超储、临期与近 7 天趋势，输出结论 + 明细。"""
    top = max(1, min(int(top or 5), 8))
    wh = _wh(warehouse_id)

    stock, low, over, expiring, trend = await asyncio.gather(
        _call(query_stock, warehouse_id=wh, limit=50),
        _call(query_low_stock, warehouse_id=wh, limit=top),
        _call(query_over_stock, warehouse_id=wh, limit=top),
        _call(query_expiring_stock, days=30, warehouse_id=wh, limit=top),
        _call(query_io_trend, days=7, warehouse_id=wh),
    )

    stock_items = _items(stock)
    stock_ok = stock.get("ok") is not False
    total_qty = _f(stock.get("sumQuantity")) if stock_ok else 0.0
    available_qty = _f(stock.get("sumAvailable")) if stock_ok else 0.0
    sku_count = len({i.get("goodsCode") for i in stock_items if i.get("goodsCode")})
    location_count = len({i.get("locationCode") for i in stock_items if i.get("locationCode")})

    low_items = _items(low)
    over_items = _items(over)
    expiring_items = _items(expiring)

    daily = [
        {
            "date": item.get("date"),
            "inboundQty": item.get("inboundQty"),
            "outboundQty": item.get("outboundQty"),
        }
        for item in _items(trend)
    ]
    inbound_qty = _f(trend.get("sumInboundQty"))
    outbound_qty = _f(trend.get("sumOutboundQty"))
    net_qty = round(inbound_qty - outbound_qty, 2)

    failed = [
        name
        for name, payload in (
            ("query_stock", stock),
            ("query_low_stock", low),
            ("query_over_stock", over),
            ("query_expiring_stock", expiring),
            ("query_io_trend", trend),
        )
        if payload.get("ok") is False
    ]

    conclusion = (
        f"库存总量 {total_qty:g}（可用 {available_qty:g}，{sku_count} 个 SKU / {location_count} 个库位）；"
        f"低库存 {len(low_items)} 个、超储 {len(over_items)} 个、30 天内临期 {len(expiring_items)} 个批次；"
        f"近 7 天入库 {inbound_qty:g}、出库 {outbound_qty:g}，净{'增' if net_qty >= 0 else '减'} {abs(net_qty):g}。"
    )

    actions: list[str] = []
    if low_items:
        worst = low_items[0]
        actions.append(f"优先补货 {worst.get('goodsName') or worst.get('goodsCode')}（缺口 {_f(worst.get('gap')):g}）")
    if over_items:
        worst = over_items[0]
        actions.append(f"{worst.get('goodsName') or worst.get('goodsCode')} 超储 {_f(worst.get('excess')):g}，建议暂停采购/促销去库存")
    if expiring_items:
        first = expiring_items[0]
        actions.append(f"临期批次 {first.get('batchNo')}（剩 {first.get('daysLeft')} 天）尽快促销或调拨")
    if not actions:
        actions.append("各口径均无异常，保持当前补货节奏即可")

    return json_text(
        {
            "kind": "skill",
            "skill": "skill_stock_health_report",
            "label": "库存健康日报",
            "warehouseId": wh,
            "generatedAt": _now(),
            "conclusion": conclusion,
            "sections": {
                "stock": {
                    "totalQty": total_qty,
                    "availableQty": available_qty,
                    "skuCount": sku_count,
                    "locationCount": location_count,
                    "rowCount": len(stock_items),
                    "truncated": bool(stock.get("truncated")),
                },
                "lowStock": {
                    "count": len(low_items),
                    "top": _top(low_items, ("goodsCode", "goodsName", "totalQty", "safetyStockMin", "gap"), top),
                },
                "overStock": {
                    "count": len(over_items),
                    "top": _top(over_items, ("goodsCode", "goodsName", "totalQty", "safetyStockMax", "excess"), top),
                },
                "expiring": {
                    "count": len(expiring_items),
                    "top": _top(expiring_items, ("goodsName", "batchNo", "locationCode", "quantity", "daysLeft"), top),
                },
                "trend": {
                    "days": int(trend.get("days") or 7),
                    "inboundQty": inbound_qty,
                    "outboundQty": outbound_qty,
                    "netQty": net_qty,
                    "daily": daily,
                },
            },
            "actions": actions,
            "failed": failed,
            "_refs": [
                refs.board_ref("库存健康看板"),
                refs.alert_ref("low"),
                refs.alert_ref("over"),
                refs.alert_ref("expiring"),
                {"type": "stock", "label": "实时库存清单", "path": "/stock/list", "query": {}},
            ]
            + [refs.goods_ref(i.get("goodsCode"), i.get("goodsName")) for i in low_items[:1]],
        }
    )


# --------------------------------------------------------------------------- #
# 2) 补货计划
# --------------------------------------------------------------------------- #
def _supplier_history() -> dict[int, dict[str, Any]]:
    """商品 → 最近/最常用供应商（商品档案没有 supplier 字段，取历史入库单）。"""
    rows = q_all(
        """
        SELECT d.goods_id, s.id AS supplier_id, s.supplier_name,
               MAX(o.create_time) AS last_time, COUNT(*) AS cnt
        FROM wms_inbound_detail d
        JOIN wms_inbound_order o ON o.id = d.order_id AND o.del_flag = 0
        LEFT JOIN wms_supplier s ON s.id = o.supplier_id
        GROUP BY d.goods_id, s.id, s.supplier_name
        ORDER BY d.goods_id, cnt DESC, last_time DESC
        """
    )
    out: dict[int, dict[str, Any]] = {}
    for r in rows:
        gid = int(r["goods_id"])
        if gid in out:
            continue
        out[gid] = {
            "supplierId": int(r["supplier_id"]) if r["supplier_id"] is not None else None,
            "supplierName": r["supplier_name"],
            "lastInboundTime": r["last_time"],
            "inboundTimes": int(r["cnt"] or 0),
        }
    return out


def _ai_drafts() -> tuple[dict[int, str], list[dict[str, Any]]]:
    """AI 已建的入库草稿（status=0）：商品 → 单号 + 最近草稿列表。"""
    rows = q_all(
        """
        SELECT d.goods_id, o.order_no, o.status, o.total_qty, o.create_time
        FROM wms_inbound_detail d
        JOIN wms_inbound_order o ON o.id = d.order_id
        WHERE o.del_flag = 0 AND o.source = 'ai' AND o.status = 0
        ORDER BY o.id DESC
        """
    )
    by_goods: dict[int, str] = {}
    orders: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in rows:
        gid = int(r["goods_id"])
        by_goods.setdefault(gid, r["order_no"])
        no = str(r["order_no"])
        if no not in seen and len(orders) < 5:
            seen.add(no)
            orders.append(
                {
                    "orderNo": no,
                    "status": int(r["status"]),
                    "statusName": _STATUS_NAME.get(int(r["status"]), "未知"),
                    "totalQty": _f(r["total_qty"]),
                    "createTime": r["create_time"],
                }
            )
    return by_goods, orders


async def skill_replenishment_plan(warehouse_id: int | None = None, top: int = 10) -> str:
    """补货计划（技能）：并行取低库存明细与建议补货量，补上历史供应商与草稿状态。"""
    top = max(1, min(int(top or 10), 15))
    wh = _wh(warehouse_id)

    low, suggest, suppliers, drafts_pair = await asyncio.gather(
        _call(query_low_stock, warehouse_id=wh, limit=top),
        _call(suggest_replenishment, warehouse_id=wh, limit=top),
        asyncio.to_thread(_supplier_history),
        asyncio.to_thread(_ai_drafts),
    )
    draft_by_goods, draft_orders = drafts_pair if isinstance(drafts_pair, tuple) else ({}, [])

    low_items = _items(low)
    suggest_by_gid = {int(i["goodsId"]): i for i in _items(suggest) if i.get("goodsId") is not None}

    rows: list[dict[str, Any]] = []
    for item in low_items:
        gid = int(item.get("goodsId") or 0)
        sug = suggest_by_gid.get(gid)
        available = _f(item.get("availableQty"))
        safety_min = _f(item.get("safetyStockMin"))
        safety_max = _f(item.get("safetyStockMax")) if sug else _f(item.get("safetyStockMax"))
        suggest_qty = _f(sug.get("suggestQty")) if sug else round(max(safety_max - available, 0), 2)
        supplier = suppliers.get(gid) or {}
        draft_no = draft_by_goods.get(gid)
        rows.append(
            {
                "goodsId": gid,
                "goodsCode": item.get("goodsCode"),
                "goodsName": item.get("goodsName"),
                "unit": item.get("unit"),
                "totalQty": _f(item.get("totalQty")),
                "availableQty": available,
                "safetyStockMin": safety_min,
                "safetyStockMax": safety_max,
                "gap": _f(item.get("gap")),
                "suggestQty": suggest_qty,
                "supplierName": supplier.get("supplierName"),
                "supplierId": supplier.get("supplierId"),
                "lastInboundTime": supplier.get("lastInboundTime"),
                "draftCreated": bool(draft_no),
                "draftOrderNo": draft_no,
            }
        )
    rows.sort(key=lambda r: r["suggestQty"], reverse=True)

    total_suggest = round(sum(r["suggestQty"] for r in rows), 2)
    pending = [r for r in rows if not r["draftCreated"]]
    conclusion = (
        f"需补货 {len(rows)} 个商品，建议补货合计 {total_suggest:g}；"
        f"其中 {len(pending)} 个还没有 AI 草稿，可直接生成入库草稿。"
        if rows
        else "当前没有触发补货的商品（可用量均高于安全库存下限）。"
    )

    return json_text(
        {
            "kind": "skill",
            "skill": "skill_replenishment_plan",
            "label": "补货计划",
            "warehouseId": wh,
            "generatedAt": _now(),
            "conclusion": conclusion,
            "count": len(rows),
            "totalSuggestQty": total_suggest,
            "draftStatus": {
                "aiDraftOrderCount": len(draft_orders),
                "goodsWithDraft": len([r for r in rows if r["draftCreated"]]),
                "goodsWithoutDraft": len(pending),
                "recentDrafts": draft_orders,
            },
            "items": rows,
            "failed": [name for name, payload in (("query_low_stock", low), ("suggest_replenishment", suggest))
                       if payload.get("ok") is False],
            "_refs": [refs.alert_ref("low")]
            + [refs.goods_ref(r["goodsCode"], r["goodsName"]) for r in rows[:2]]
            + [refs.inbound_ref(d["orderNo"]) for d in draft_orders[:1]],
        }
    )


# --------------------------------------------------------------------------- #
# 3) 单据流水线巡检
# --------------------------------------------------------------------------- #
def _waiting_days(create_time: Any) -> int:
    if not create_time:
        return 0
    text = str(create_time)[:19]
    for fmt in (_TIME_FMT, "%Y-%m-%d"):
        try:
            started = datetime.strptime(text, fmt)
            return max((datetime.now() - started).days, 0)
        except ValueError:
            continue
    return 0


def _status_name(kind: str, status: Any) -> str | None:
    if status is None:
        return None
    names = _FREEZE_STATUS if kind == "freeze" else _STATUS_NAME
    return names.get(int(status), str(status))


def _status_tally(items: list[dict[str, Any]], kind: str) -> dict[str, int]:
    tally: dict[str, int] = {}
    for item in items:
        name = _status_name(kind, item.get("status"))
        if name is None:
            continue
        tally[name] = tally.get(name, 0) + 1
    return tally


async def skill_order_pipeline_review(
    days: int = 30,
    overdue_days: int = 3,
    warehouse_id: int | None = None,
    top: int = 5,
) -> str:
    """单据流水线巡检（技能）：并行统计各类型各状态单据数，并挑出超过 N 天未审核的单据。"""
    days = max(1, min(int(days or 30), 180))
    overdue_days = max(1, min(int(overdue_days or 3), 90))
    top = max(1, min(int(top or 5), 10))
    wh = _wh(warehouse_id)

    dist, inbound, outbound, transfer, adjust, check, freeze = await asyncio.gather(
        _call(query_order_status_dist, kind="all", days=days),
        _call(query_inbound_orders, days=days, warehouse_id=wh, limit=50),
        _call(query_outbound_orders, days=days, warehouse_id=wh, limit=50),
        _call(query_other_orders, order_type="transfer", days=days, limit=20),
        _call(query_other_orders, order_type="adjust", days=days, limit=20),
        _call(query_other_orders, order_type="check", days=days, limit=20),
        _call(query_other_orders, order_type="freeze", days=days, limit=20),
    )

    sources: list[tuple[str, str, dict[str, Any]]] = [
        ("inbound", "入库单", inbound),
        ("outbound", "出库单", outbound),
        ("transfer", "移库单", transfer),
        ("adjust", "调整单", adjust),
        ("check", "盘点单", check),
        ("freeze", "冻结单", freeze),
    ]

    by_type: dict[str, dict[str, Any]] = {}
    overdue: list[dict[str, Any]] = []
    total = 0
    pending = 0

    for kind, label, payload in sources:
        items = _items(payload)
        tally = _status_tally(items, kind)
        count = int(payload.get("count") or len(items))
        total += count
        waiting = [i for i in items if int(i.get("status") or 0) in (0, 1)]
        pending += len(waiting)
        for item in waiting:
            waited = _waiting_days(item.get("createTime"))
            if waited > overdue_days:
                overdue.append(
                    {
                        "kind": kind,
                        "kindLabel": label,
                        "orderNo": item.get("orderNo"),
                        "status": int(item.get("status") or 0),
                        "statusName": _status_name(kind, item.get("status")),
                        "waitingDays": waited,
                        "totalQty": _f(item.get("totalQty") or item.get("quantity")),
                        "createTime": item.get("createTime"),
                    }
                )
        by_type[kind] = {"label": label, "count": count, "statuses": tally, "truncated": bool(payload.get("truncated"))}

    # 入库/出库以 query_order_status_dist 为准（它按状态聚合，不受 limit 影响）
    dist_items = _items(dist)
    if dist_items:
        for kind in ("inbound", "outbound"):
            tally = {
                _status_name(kind, i.get("status")): int(i["count"])
                for i in dist_items
                if i.get("kind") == kind
            }
            if tally:
                by_type[kind]["statuses"] = tally
                by_type[kind]["count"] = sum(tally.values())

    overdue.sort(key=lambda r: r["waitingDays"], reverse=True)
    draft_count = sum(v for data in by_type.values() for k, v in data["statuses"].items() if k == "草稿")

    conclusion = (
        f"近 {days} 天单据共 {total} 张，待处理（草稿/待审核）{pending} 张，"
        f"其中 {len(overdue)} 张超过 {overdue_days} 天仍未审核。"
    )

    return json_text(
        {
            "kind": "skill",
            "skill": "skill_order_pipeline_review",
            "label": "单据流水线巡检",
            "generatedAt": _now(),
            "days": days,
            "overdueDays": overdue_days,
            "conclusion": conclusion,
            "totalOrders": total,
            "pendingOrders": pending,
            "draftOrders": draft_count,
            "overdueCount": len(overdue),
            "byType": by_type,
            "overdue": overdue[:top],
            "failed": [
                name
                for name, payload in (
                    ("query_order_status_dist", dist),
                    ("query_inbound_orders", inbound),
                    ("query_outbound_orders", outbound),
                    ("query_other_orders:transfer", transfer),
                    ("query_other_orders:adjust", adjust),
                    ("query_other_orders:check", check),
                    ("query_other_orders:freeze", freeze),
                )
                if payload.get("ok") is False
            ],
            "_refs": [refs.board_ref("单据流水线看板")]
            + [
                (refs.inbound_ref(o["orderNo"]) if o["kind"] == "inbound" else refs.outbound_ref(o["orderNo"]))
                for o in overdue[:2]
                if o.get("orderNo")
            ],
        }
    )


# --------------------------------------------------------------------------- #
# 注册信息（供 registry / supervisor 使用）
# --------------------------------------------------------------------------- #
SKILL_SPECS: list[dict[str, Any]] = [
    {
        "key": "skill_stock_health_report",
        "label": "库存健康日报",
        "description": (
            "复合技能：一次给出库存总量/可用量、低库存、超储、30 天临期与近 7 天出入库趋势的体检报告。"
            "用户说「给我个体检报告」「库存健康状况怎么样」「有没有异常」时优先用它。"
        ),
        "tool": skill_stock_health_report,
    },
    {
        "key": "skill_replenishment_plan",
        "label": "补货计划",
        "description": (
            "复合技能：低库存明细 + 历史供应商 + 建议补货量 + 是否已生成 AI 草稿。"
            "用户问「该怎么补货」「补多少」「要不要下单」时优先用它，不要再分别派 alert_agent。"
        ),
        "tool": skill_replenishment_plan,
    },
    {
        "key": "skill_order_pipeline_review",
        "label": "单据流水线巡检",
        "description": (
            "复合技能：各类型（入库/出库/移库/调整/盘点/冻结）各状态单据数量 + 超过 N 天未审核的单据清单。"
            "用户问「单据有没有积压」「有没有卡住没审的」时优先用它。"
        ),
        "tool": skill_order_pipeline_review,
    },
]

SKILL_KEYS: list[str] = [s["key"] for s in SKILL_SPECS]
SKILL_FUNCS: dict[str, Callable[..., Awaitable[str]]] = {s["key"]: s["tool"] for s in SKILL_SPECS}


async def run_skill(key: str, args: dict[str, Any] | None = None) -> str:
    """按 key 执行技能（供主管包装成工具时复用）。"""
    func = SKILL_FUNCS.get(key)
    if func is None:
        return json_text({"ok": False, "message": f"未注册的技能：{key}"})
    return await func(**(args or {}))
