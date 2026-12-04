"""单据管理专家工具。

唯一允许的业务写入：wms_inbound_order(+detail) / wms_outbound_order(+detail)，
且固定 status=0、source='ai'。绝不 UPDATE / DELETE wms_stock。
"""

from __future__ import annotations

import contextvars
import json
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from langchain_core.tools import tool
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection

from app.agent import references as refs
from app.agent.tools_master import MASTER_TOOLS
from app.core.db import json_text, q_page, tx

MAX_ROWS = 50

# 当前操作人（由 supervisor 在每轮对话开始时设置）
_OPERATOR: contextvars.ContextVar[tuple[str | None, int | None]] = contextvars.ContextVar(
    "wms_ai_operator", default=("AI助手", None)
)


def set_operator(username: str | None, user_id: int | None) -> None:
    _OPERATOR.set((username or "AI助手", user_id))


def _operator() -> tuple[str, int | None]:
    name, uid = _OPERATOR.get()
    return name or "AI助手", uid


# --------------------------------------------------------------------------- #
# 通用小工具
# --------------------------------------------------------------------------- #
def _num(value: Any, default: Decimal = Decimal("0")) -> Decimal:
    if value is None or value == "":
        return default
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return default


def _f(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def _like(keyword: str | None) -> str:
    return f"%{(keyword or '').strip()}%"


def _next_order_no(conn: Connection, table: str, prefix: str) -> str:
    """单号规则与 Java 一致：前缀 + yyyyMMdd + 4 位当日流水。"""
    day = datetime.now().strftime("%Y%m%d")
    head = f"{prefix}{day}"
    row = conn.execute(
        text(f"SELECT order_no FROM {table} WHERE order_no LIKE :lik ORDER BY order_no DESC LIMIT 1"),
        {"lik": f"{head}%"},
    ).first()
    seq = 1
    if row:
        try:
            seq = int(str(row[0])[-4:]) + 1
        except (TypeError, ValueError):
            seq = 1
    for _ in range(50):
        candidate = f"{head}{seq:04d}"
        exists = conn.execute(
            text(f"SELECT 1 FROM {table} WHERE order_no = :no LIMIT 1"), {"no": candidate}
        ).first()
        if not exists:
            return candidate
        seq += 1
    return f"{head}{seq:04d}"


def _parse_items(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = raw.strip()
        if not raw:
            return []
        raw = json.loads(raw)
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        raise ValueError("明细格式错误：items 必须是 JSON 数组")
    out: list[dict[str, Any]] = []
    for line in raw:
        if not isinstance(line, dict):
            raise ValueError("明细格式错误：数组元素必须是对象")
        out.append(
            {
                "goods_id": int(line.get("goodsId") or line.get("goods_id") or 0),
                "goods_code": str(line.get("goodsCode") or line.get("goods_code") or line.get("goodsName") or line.get("goods_name") or "").strip(),
                "location_id": int(line.get("locationId") or line.get("location_id") or 0),
                "location_code": str(line.get("locationCode") or line.get("location_code") or "").strip(),
                "batch_no": str(line.get("batchNo") or line.get("batch_no") or "").strip(),
                "quantity": _num(line.get("quantity")),
                "price": line.get("price"),
                "production_date": line.get("productionDate") or line.get("production_date"),
                "expiry_date": line.get("expiryDate") or line.get("expiry_date"),
                "remark": line.get("remark"),
            }
        )
    return out


def _load_goods(conn: Connection, ids: set[int]) -> dict[int, dict[str, Any]]:
    if not ids:
        return {}
    stmt = text(
        "SELECT id, goods_code, goods_name, unit, batch_managed, shelf_life_days,"
        " purchase_price, sale_price, safety_stock_min, safety_stock_max"
        " FROM wms_goods WHERE del_flag = 0 AND id IN :ids"
    ).bindparams(bindparam("ids", expanding=True))
    rows = conn.execute(stmt, {"ids": list(ids)}).all()
    return {int(r[0]): dict(r._mapping) for r in rows}


def _load_locations(conn: Connection, ids: set[int]) -> dict[int, dict[str, Any]]:
    if not ids:
        return {}
    stmt = text(
        "SELECT id, location_code, warehouse_id, area_id, status FROM wms_location"
        " WHERE del_flag = 0 AND id IN :ids"
    ).bindparams(bindparam("ids", expanding=True))
    rows = conn.execute(stmt, {"ids": list(ids)}).all()
    return {int(r[0]): dict(r._mapping) for r in rows}


def _resolve_ids(conn: Connection, items: list[dict[str, Any]]) -> None:
    """允许用编码/名称代替数字 ID：模型给得出「A-01-01」「G10001」但常常给不出库位 ID。"""
    for line in items:
        if not line.get("goods_id"):
            key = (line.get("goods_code") or "").strip()
            if key:
                row = conn.execute(
                    text(
                        "SELECT id FROM wms_goods WHERE del_flag = 0"
                        " AND (goods_code = :k OR goods_name = :k OR goods_name LIKE CONCAT('%', :k, '%'))"
                        " ORDER BY (goods_code = :k) DESC, id LIMIT 1"
                    ),
                    {"k": key},
                ).first()
                if row:
                    line["goods_id"] = int(row[0])
        if not line.get("location_id"):
            key = (line.get("location_code") or "").strip()
            if key:
                row = conn.execute(
                    text(
                        "SELECT id FROM wms_location WHERE del_flag = 0 AND location_code = :k"
                        " ORDER BY id LIMIT 1"
                    ),
                    {"k": key},
                ).first()
                if row:
                    line["location_id"] = int(row[0])


def _validate_header(conn: Connection, warehouse_id: int, items: list[dict[str, Any]]) -> tuple[dict[int, dict], dict[int, dict]]:
    if not items:
        raise ValueError("明细不能为空")
    _resolve_ids(conn, items)
    wh = conn.execute(
        text("SELECT id, warehouse_name FROM wms_warehouse WHERE del_flag = 0 AND id = :id"),
        {"id": warehouse_id},
    ).first()
    if not wh:
        raise ValueError(f"仓库不存在：warehouseId={warehouse_id}")

    for idx, line in enumerate(items, start=1):
        if line["goods_id"] <= 0:
            raise ValueError(f"第 {idx} 行缺少 goodsId")
        if line["location_id"] <= 0:
            raise ValueError(f"第 {idx} 行缺少 locationId")
        if line["quantity"] <= 0:
            raise ValueError(f"第 {idx} 行数量必须大于 0")
        if line["price"] is not None and _num(line["price"]) < 0:
            raise ValueError(f"第 {idx} 行单价不能为负")

    goods = _load_goods(conn, {l["goods_id"] for l in items})
    locations = _load_locations(conn, {l["location_id"] for l in items})

    for idx, line in enumerate(items, start=1):
        g = goods.get(line["goods_id"])
        if not g:
            raise ValueError(f"第 {idx} 行商品不存在：goodsId={line['goods_id']}")
        loc = locations.get(line["location_id"])
        if not loc:
            raise ValueError(f"第 {idx} 行库位不存在：locationId={line['location_id']}")
        if int(loc["warehouse_id"]) != warehouse_id:
            raise ValueError(
                f"第 {idx} 行库位[{loc['location_code']}]不属于仓库 {warehouse_id}"
            )
        if int(g.get("batch_managed") or 0) == 1 and not line["batch_no"]:
            # 批次管理商品未给批次时自动生成一个可追溯的临时批次，并在结果里标注，
            # 避免"只差一个批次号就整单建不出来"。人工审核时可直接改成真实批次。
            line["batch_no"] = f"AUTO{datetime.now().strftime('%Y%m%d%H%M%S')}"
            line["_batch_auto"] = True
    return goods, locations


def _auto_expiry(goods_row: dict[str, Any], line: dict[str, Any]) -> str | None:
    expiry = line.get("expiry_date")
    if expiry:
        return str(expiry)
    shelf = int(goods_row.get("shelf_life_days") or 0)
    prod = line.get("production_date")
    if shelf > 0 and prod:
        return (date.fromisoformat(str(prod)[:10]) + timedelta(days=shelf)).isoformat()
    return None


# --------------------------------------------------------------------------- #
# 单据查询
# --------------------------------------------------------------------------- #
@tool
def query_inbound_orders(
    status: int | None = None,
    order_no: str = "",
    warehouse_id: int | None = None,
    days: int = 30,
    limit: int = 20,
) -> str:
    """查询入库单列表。

    参数：
    - status: 单据状态过滤：0草稿 1待审核 2已入库 3已作废；留空表示全部。
    - order_no: 单号模糊关键词（如 RK2026）。
    - warehouse_id: 仓库ID；留空表示全部。
    - days: 最近天数，1-365，默认 30。
    - limit: 返回条数，1-50。

    返回 JSON：count、items（orderNo、warehouseName、supplierName、orderType、status、statusName、totalQty、totalAmount、creator、source、createTime）。
    """
    return _query_orders("in", status, order_no, warehouse_id, days, limit)


@tool
def query_outbound_orders(
    status: int | None = None,
    order_no: str = "",
    warehouse_id: int | None = None,
    days: int = 30,
    limit: int = 20,
) -> str:
    """查询出库单列表。

    参数：
    - status: 0草稿 1待审核 2已出库 3已作废；留空表示全部。
    - order_no: 单号模糊关键词（如 CK2026）。
    - warehouse_id: 仓库ID；留空表示全部。
    - days: 最近天数，1-365，默认 30。
    - limit: 返回条数，1-50。

    返回 JSON：count、items（orderNo、warehouseName、customerName、orderType、status、statusName、totalQty、totalAmount、creator、source、createTime）。
    """
    return _query_orders("out", status, order_no, warehouse_id, days, limit)


STATUS_NAME = {0: "草稿", 1: "待审核", 2: "已完成", 3: "已作废"}


def _query_orders(
    kind: str,
    status: int | None,
    order_no: str,
    warehouse_id: int | None,
    days: int,
    limit: int,
) -> str:
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    days = max(1, min(int(days or 30), 365))
    is_in = kind == "in"
    table = "wms_inbound_order" if is_in else "wms_outbound_order"
    partner_table = "wms_supplier" if is_in else "wms_customer"
    partner_col = "supplier_id" if is_in else "customer_id"
    partner_name = "supplier_name" if is_in else "customer_name"
    done_col = "inbound_time" if is_in else "outbound_time"

    sql = f"""
        SELECT o.id, o.order_no, o.order_type, o.status, o.total_qty, o.total_amount,
               o.creator, o.source, o.remark, o.create_time, o.audit_time, o.{done_col} AS done_time,
               w.warehouse_name, p.{partner_name} AS partner_name
        FROM {table} o
        LEFT JOIN wms_warehouse w ON w.id = o.warehouse_id
        LEFT JOIN {partner_table} p ON p.id = o.{partner_col}
        WHERE o.del_flag = 0 AND o.create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
    """
    params: dict[str, Any] = {"days": days}
    if status is not None and str(status) != "":
        sql += " AND o.status = :st"
        params["st"] = int(status)
    if (order_no or "").strip():
        sql += " AND o.order_no LIKE :no"
        params["no"] = _like(order_no)
    if warehouse_id:
        sql += " AND o.warehouse_id = :wh"
        params["wh"] = int(warehouse_id)
    sql += " ORDER BY o.create_time DESC, o.id DESC LIMIT :lim"

    rows, truncated = q_page(sql, params, limit)
    items = [
        {
            "orderId": r["id"],
            "orderNo": r["order_no"],
            "orderType": r["order_type"],
            "status": int(r["status"]),
            "statusName": STATUS_NAME.get(int(r["status"]), "未知"),
            "warehouseName": r["warehouse_name"],
            "partnerName": r["partner_name"],
            "totalQty": _f(r["total_qty"]),
            "totalAmount": _f(r["total_amount"]),
            "creator": r["creator"],
            "source": r["source"],
            "remark": r["remark"],
            "createTime": r["create_time"],
            "doneTime": r["done_time"],
        }
        for r in rows
    ]
    ref_builder = refs.inbound_ref if is_in else refs.outbound_ref
    return json_text(
        {
            "kind": "inbound" if is_in else "outbound",
            "count": len(items),
            "days": days,
            "truncated": truncated,
            "items": items,
            "_refs": [ref_builder(i["orderNo"]) for i in items[:3]],
        }
    )


_OTHER_SQL: dict[str, str] = {
    "transfer": """
        SELECT t.order_no, t.status, t.quantity, t.batch_no, t.create_time,
               w.warehouse_name, fl.location_code AS from_code, tl.location_code AS to_code,
               g.goods_code, g.goods_name, g.unit
        FROM wms_transfer_order t
        JOIN wms_goods g ON g.id = t.goods_id
        JOIN wms_warehouse w ON w.id = t.warehouse_id
        JOIN wms_location fl ON fl.id = t.from_location_id
        JOIN wms_location tl ON tl.id = t.to_location_id
        WHERE t.del_flag = 0 AND t.create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
        ORDER BY t.create_time DESC, t.id DESC LIMIT :lim
    """,
    "adjust": """
        SELECT a.order_no, a.status, a.adjust_type, a.before_qty, a.adjust_qty, a.after_qty,
               a.reason, a.batch_no, a.create_time, w.warehouse_name, l.location_code,
               g.goods_code, g.goods_name, g.unit
        FROM wms_stock_adjust a
        JOIN wms_goods g ON g.id = a.goods_id
        JOIN wms_warehouse w ON w.id = a.warehouse_id
        JOIN wms_location l ON l.id = a.location_id
        WHERE a.del_flag = 0 AND a.create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
        ORDER BY a.create_time DESC, a.id DESC LIMIT :lim
    """,
    "check": """
        SELECT c.order_no, c.check_type, c.status, c.total_items, c.diff_items,
               c.checker, c.check_time, c.create_time, w.warehouse_name
        FROM wms_check_order c
        JOIN wms_warehouse w ON w.id = c.warehouse_id
        WHERE c.del_flag = 0 AND c.create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
        ORDER BY c.create_time DESC, c.id DESC LIMIT :lim
    """,
    "freeze": """
        SELECT f.order_no, f.status, f.freeze_qty, f.batch_no, f.reason, f.unfreeze_by,
               f.unfreeze_time, f.create_time, w.warehouse_name, l.location_code,
               g.goods_code, g.goods_name, g.unit
        FROM wms_freeze_order f
        JOIN wms_goods g ON g.id = f.goods_id
        JOIN wms_warehouse w ON w.id = f.warehouse_id
        JOIN wms_location l ON l.id = f.location_id
        WHERE f.del_flag = 0 AND f.create_time >= DATE_SUB(NOW(), INTERVAL :days DAY)
        ORDER BY f.create_time DESC, f.id DESC LIMIT :lim
    """,
}


@tool
def query_other_orders(order_type: str = "transfer", status: int | None = None, days: int = 30, limit: int = 20) -> str:
    """查询其他类型单据：移库单 / 库存调整单 / 盘点单 / 冻结单。

    参数：
    - order_type: 单据类型，必填，取值 transfer（移库）、adjust（调整）、check（盘点）、freeze（冻结）。
    - status: 状态过滤；留空表示全部。冻结单：1冻结中 2已解冻。
    - days: 最近天数，1-365，默认 30。
    - limit: 返回条数，1-50。

    返回 JSON：type、count、items（每种类型的字段略有差异，均含 orderNo / status / createTime）。
    """
    kind = (order_type or "transfer").strip().lower()
    if kind not in _OTHER_SQL:
        return json_text(
            {
                "ok": False,
                "message": "order_type 只能是 transfer / adjust / check / freeze",
            }
        )
    limit = max(1, min(int(limit or 20), MAX_ROWS))
    days = max(1, min(int(days or 30), 365))
    sql = _OTHER_SQL[kind]
    params: dict[str, Any] = {"days": days}
    if status is not None and str(status) != "":
        alias = {"transfer": "t", "adjust": "a", "check": "c", "freeze": "f"}[kind]
        sql = sql.replace("WHERE ", f"WHERE {alias}.status = :st AND ", 1)
        params["st"] = int(status)
    rows, truncated = q_page(sql, params, limit)
    items: list[dict[str, Any]] = []
    for r in rows:
        row = {_camel(k): _clean(v) for k, v in r.items()}
        row["statusName"] = STATUS_NAME.get(int(r["status"]), "未知") if r.get("status") is not None else None
        items.append(row)
    other_ref = {
        "freeze": refs.freeze_ref,
        "transfer": refs.transfer_ref,
        "adjust": refs.adjust_ref,
        "check": refs.check_ref,
    }[kind]
    return json_text(
        {
            "type": kind,
            "count": len(items),
            "days": days,
            "truncated": truncated,
            "items": items,
            "_refs": [other_ref(i["orderNo"]) for i in items[:3] if i.get("orderNo")],
        }
    )


def _camel(key: str) -> str:
    parts = key.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def _clean(value: Any) -> Any:
    if isinstance(value, Decimal):
        return _f(value)
    return value


# --------------------------------------------------------------------------- #
# 草稿创建
# --------------------------------------------------------------------------- #
@tool
def create_inbound_draft(
    warehouse_id: int,
    items: list[dict[str, Any]],
    supplier_id: int | None = None,
    order_type: str = "purchase",
    remark: str = "",
) -> str:
    """创建「入库草稿单」（status=0，source=ai），需人工在后台提交与审核。

    参数：
    - warehouse_id: 仓库ID（必填，1=中央仓，2=华东分仓）。
    - items: JSON 数组字符串，每个元素形如
      {"goodsId":1,"locationId":1,"batchNo":"B241201","quantity":100,"price":89.0,"productionDate":"2024-11-01"}。
      goodsId 可用 goodsCode 代替、locationId 可用 locationCode 代替，quantity 必填；
      batchNo 可留空——批次管理商品会由系统自动生成 AUTO 批次并在返回的 autoBatch 中给出，
      **不要因为缺批次号而拒绝建单**。
    - supplier_id: 供应商ID，可空。
    - order_type: purchase（采购入库，默认）/ return（退货入库）/ other。
    - remark: 备注，可空。

    返回 JSON：成功为 {"ok":true,"orderId":..,"orderNo":"RK202611190001",...}；
    校验失败为 {"ok":false,"message":"中文原因"}。
    """
    try:
        lines = _parse_items(items)
    except Exception as exc:  # noqa: BLE001
        return json_text({"ok": False, "message": f"明细解析失败：{exc}"})

    order_type = (order_type or "purchase").strip() or "purchase"
    if order_type not in ("purchase", "return", "other"):
        order_type = "purchase"
    operator, operator_id = _operator()

    try:
        with tx() as conn:
            goods, locations = _validate_header(conn, int(warehouse_id), lines)
            order_no = _next_order_no(conn, "wms_inbound_order", "RK")
            total_qty = sum((l["quantity"] for l in lines), Decimal("0"))
            total_amount = Decimal("0")
            detail_rows = []
            for line in lines:
                g = goods[line["goods_id"]]
                price = _num(line["price"], _num(g.get("purchase_price")))
                amount = (line["quantity"] * price).quantize(Decimal("0.01"))
                total_amount += amount
                detail_rows.append(
                    {
                        "goods_id": line["goods_id"],
                        "location_id": line["location_id"],
                        "batch_no": line["batch_no"] or None,
                        "quantity": line["quantity"],
                        "price": price,
                        "amount": amount,
                        "production_date": line.get("production_date"),
                        "expiry_date": _auto_expiry(g, line),
                        "remark": line.get("remark"),
                    }
                )
            result = conn.execute(
                text(
                    "INSERT INTO wms_inbound_order"
                    " (order_no, warehouse_id, supplier_id, order_type, status, total_qty,"
                    "  total_amount, creator, creator_id, source, remark)"
                    " VALUES (:order_no, :warehouse_id, :supplier_id, :order_type, 0, :total_qty,"
                    "  :total_amount, :creator, :creator_id, 'ai', :remark)"
                ),
                {
                    "order_no": order_no,
                    "warehouse_id": int(warehouse_id),
                    "supplier_id": int(supplier_id) if supplier_id else None,
                    "order_type": order_type,
                    "total_qty": total_qty,
                    "total_amount": total_amount,
                    "creator": operator,
                    "creator_id": operator_id,
                    "remark": (remark or "")[:500] or None,
                },
            )
            order_id = int(result.lastrowid)
            conn.execute(
                text(
                    "INSERT INTO wms_inbound_detail"
                    " (order_id, goods_id, location_id, batch_no, quantity, price, amount,"
                    "  production_date, expiry_date, remark)"
                    " VALUES (:order_id, :goods_id, :location_id, :batch_no, :quantity, :price,"
                    "  :amount, :production_date, :expiry_date, :remark)"
                ),
                [{"order_id": order_id, **row} for row in detail_rows],
            )
    except ValueError as exc:
        return json_text({"ok": False, "message": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return json_text({"ok": False, "message": f"创建入库草稿失败：{exc}"})

    return json_text(
        {
            "ok": True,
            "orderId": order_id,
            "orderNo": order_no,
            "status": 0,
            "statusName": "草稿",
            "source": "ai",
            "itemCount": len(detail_rows),
            "totalQty": _f(total_qty),
            "totalAmount": _f(total_amount),
            "message": "入库草稿已创建，状态为草稿(0)，需人工提交与审核后才会真正入库。",
            "autoBatch": [l["batch_no"] for l in lines if l.get("_batch_auto")],
            "_refs": [refs.inbound_ref(order_no)],
        }
    )


@tool
def create_outbound_draft(
    warehouse_id: int,
    items: list[dict[str, Any]],
    customer_id: int | None = None,
    order_type: str = "sale",
    remark: str = "",
) -> str:
    """创建「出库草稿单」（status=0，source=ai），创建前逐行校验可用库存，任一不足则整单拒绝。

    参数：
    - warehouse_id: 仓库ID（必填）。
    - items: JSON 数组字符串，每个元素形如
      {"goodsId":1,"locationId":1,"batchNo":"B240901","quantity":300,"price":129.0}。
      goodsId 可用 goodsCode 代替、locationId 可用 locationCode 代替，quantity 必填；
      batchNo 可留空——批次管理商品会由系统自动生成 AUTO 批次并在返回的 autoBatch 中给出，
      **不要因为缺批次号而拒绝建单**。
    - customer_id: 客户ID，可空。
    - order_type: sale（销售出库，默认）/ transfer（调拨）/ other。
    - remark: 备注，可空。

    可用量口径：available = quantity - frozen_qty；不足时返回 ok=false 与中文原因（整单不落库）。
    """
    try:
        lines = _parse_items(items)
    except Exception as exc:  # noqa: BLE001
        return json_text({"ok": False, "message": f"明细解析失败：{exc}"})

    order_type = (order_type or "sale").strip() or "sale"
    if order_type not in ("sale", "transfer", "other"):
        order_type = "sale"
    operator, operator_id = _operator()

    try:
        with tx() as conn:
            goods, locations = _validate_header(conn, int(warehouse_id), lines)

            # 同一 (库位, 商品, 批次) 的需求量先聚合，避免多行分别校验时超发
            need: dict[tuple[int, int, str], Decimal] = {}
            for line in lines:
                key = (line["location_id"], line["goods_id"], line["batch_no"])
                need[key] = need.get(key, Decimal("0")) + line["quantity"]

            for (location_id, goods_id, batch_no), want in need.items():
                stock = conn.execute(
                    text(
                        "SELECT quantity, frozen_qty FROM wms_stock"
                        " WHERE warehouse_id = :wh AND location_id = :lid"
                        "   AND goods_id = :gid AND batch_no = :bn FOR UPDATE"
                    ),
                    {"wh": int(warehouse_id), "lid": location_id, "gid": goods_id, "bn": batch_no},
                ).first()
                qty = Decimal(str(stock[0])) if stock else Decimal("0")
                frozen = Decimal(str(stock[1])) if stock else Decimal("0")
                available = qty - frozen
                if available < want:
                    loc_code = locations[location_id]["location_code"]
                    goods_name = goods[goods_id]["goods_name"]
                    return json_text(
                        {
                            "ok": False,
                            "message": (
                                f"库位[{loc_code}] 商品[{goods_name}] 可用 {_f(available):g} "
                                f"不足 {_f(want):g}，已拒绝整单创建"
                            ),
                        }
                    )

            order_no = _next_order_no(conn, "wms_outbound_order", "CK")
            total_qty = sum((l["quantity"] for l in lines), Decimal("0"))
            total_amount = Decimal("0")
            detail_rows = []
            for line in lines:
                g = goods[line["goods_id"]]
                price = _num(line["price"], _num(g.get("sale_price")))
                amount = (line["quantity"] * price).quantize(Decimal("0.01"))
                total_amount += amount
                detail_rows.append(
                    {
                        "goods_id": line["goods_id"],
                        "location_id": line["location_id"],
                        "batch_no": line["batch_no"] or None,
                        "quantity": line["quantity"],
                        "price": price,
                        "amount": amount,
                        "remark": line.get("remark"),
                    }
                )
            result = conn.execute(
                text(
                    "INSERT INTO wms_outbound_order"
                    " (order_no, warehouse_id, customer_id, order_type, status, total_qty,"
                    "  total_amount, creator, creator_id, source, remark)"
                    " VALUES (:order_no, :warehouse_id, :customer_id, :order_type, 0, :total_qty,"
                    "  :total_amount, :creator, :creator_id, 'ai', :remark)"
                ),
                {
                    "order_no": order_no,
                    "warehouse_id": int(warehouse_id),
                    "customer_id": int(customer_id) if customer_id else None,
                    "order_type": order_type,
                    "total_qty": total_qty,
                    "total_amount": total_amount,
                    "creator": operator,
                    "creator_id": operator_id,
                    "remark": (remark or "")[:500] or None,
                },
            )
            order_id = int(result.lastrowid)
            conn.execute(
                text(
                    "INSERT INTO wms_outbound_detail"
                    " (order_id, goods_id, location_id, batch_no, quantity, price, amount, remark)"
                    " VALUES (:order_id, :goods_id, :location_id, :batch_no, :quantity, :price,"
                    "  :amount, :remark)"
                ),
                [{"order_id": order_id, **row} for row in detail_rows],
            )
    except ValueError as exc:
        return json_text({"ok": False, "message": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return json_text({"ok": False, "message": f"创建出库草稿失败：{exc}"})

    return json_text(
        {
            "ok": True,
            "orderId": order_id,
            "orderNo": order_no,
            "status": 0,
            "statusName": "草稿",
            "source": "ai",
            "itemCount": len(detail_rows),
            "totalQty": _f(total_qty),
            "totalAmount": _f(total_amount),
            "message": "出库草稿已创建（已通过可用库存校验），状态为草稿(0)，需人工提交与审核。",
            "_refs": [refs.outbound_ref(order_no)],
        }
    )


ORDER_TOOLS = [
    query_inbound_orders,
    query_outbound_orders,
    query_other_orders,
    create_inbound_draft,
    create_outbound_draft,
    *MASTER_TOOLS,
]
ORDER_TOOL_MAP = {t.name: t for t in ORDER_TOOLS}
