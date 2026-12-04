"""主数据检索工具：让单据专家能把「65W 充电器」「A-01-01」「绿联」这类业务名称
转换成建单所需的 ID。没有这层，AI 根本无法构造合法的入库/出库草稿。

全部只读，返回紧凑 JSON（count / items / truncated）。
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.agent import references as refs
from app.core.db import q_all, q_one, tx

LIMIT_MAX = 50


def _limit(limit: int | None, default: int = 20) -> int:
    try:
        n = int(limit if limit is not None else default)
    except (TypeError, ValueError):
        n = default
    return max(1, min(LIMIT_MAX, n))


def dumps(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, default=str)


@tool
def query_goods_options(keyword: str = "", limit: int = 20) -> str:
    """按名称/编码检索商品主数据，返回 id、编码、名称、单位、是否批次管理、保质期、参考进价。
    建入库/出库草稿前必须先用它拿到 goodsId。

    参数：
    - keyword: 商品名称或编码关键字，可为空表示前 N 条。
    - limit: 返回条数，1-50。
    """
    like = f"%{(keyword or '').strip()}%"
    rows = q_all(
        "SELECT id, goods_code, goods_name, unit, batch_managed, shelf_life_days,"
        " safety_stock_min, safety_stock_max, purchase_price"
        " FROM wms_goods WHERE del_flag = 0 AND status = 1"
        " AND (:kw = '%%' OR goods_code LIKE :kw OR goods_name LIKE :kw)"
        " ORDER BY (goods_code = :exact) DESC, id LIMIT :lim",
        {"kw": like, "exact": (keyword or "").strip(), "lim": _limit(limit)},
    )
    items = [
        {
            "goodsId": int(r["id"]),
            "goodsCode": r["goods_code"],
            "goodsName": r["goods_name"],
            "unit": r["unit"],
            "batchManaged": int(r["batch_managed"] or 0),
            "shelfLifeDays": int(r["shelf_life_days"] or 0),
            "safetyStockMin": float(r["safety_stock_min"] or 0),
            "safetyStockMax": float(r["safety_stock_max"] or 0),
            "purchasePrice": float(r["purchase_price"] or 0),
        }
        for r in rows
    ]
    return dumps({"kind": "goods_options", "count": len(items), "items": items})


@tool
def query_location_options(warehouse_id: int | None = None, keyword: str = "", limit: int = 20) -> str:
    """按仓库/库位编码检索可用库位，返回 id、库位编码、所属仓库与库区。
    建草稿前必须先用它拿到 locationId（且库位必须属于目标仓库）。

    参数：
    - warehouse_id: 仓库ID，可空表示全部仓库。
    - keyword: 库位编码关键字（如 A-01），可空。
    - limit: 返回条数，1-50。
    """
    like = f"%{(keyword or '').strip()}%"
    rows = q_all(
        "SELECT l.id, l.location_code, l.warehouse_id, l.area_id, l.status,"
        " w.warehouse_name, a.area_name"
        " FROM wms_location l"
        " LEFT JOIN wms_warehouse w ON w.id = l.warehouse_id"
        " LEFT JOIN wms_area a ON a.id = l.area_id"
        " WHERE l.del_flag = 0"
        " AND (:wh IS NULL OR l.warehouse_id = :wh)"
        " AND (:kw = '%%' OR l.location_code LIKE :kw)"
        " ORDER BY l.warehouse_id, l.location_code LIMIT :lim",
        {"wh": warehouse_id, "kw": like, "lim": _limit(limit)},
    )
    items = [
        {
            "locationId": int(r["id"]),
            "locationCode": r["location_code"],
            "warehouseId": int(r["warehouse_id"]),
            "warehouseName": r["warehouse_name"],
            "areaName": r["area_name"],
            "status": int(r["status"] or 0),
        }
        for r in rows
    ]
    return dumps({"kind": "location_options", "count": len(items), "items": items})


@tool
def query_warehouse_options() -> str:
    """列出所有可用仓库（id、名称、地址），用于确认 warehouseId。"""
    rows = q_all(
        "SELECT id, warehouse_name, warehouse_code, address FROM wms_warehouse"
        " WHERE del_flag = 0 ORDER BY id",
        {},
    )
    items = [
        {
            "warehouseId": int(r["id"]),
            "warehouseName": r["warehouse_name"],
            "warehouseCode": r["warehouse_code"],
            "address": r["address"],
        }
        for r in rows
    ]
    return dumps({"kind": "warehouse_options", "count": len(items), "items": items})


@tool
def query_supplier_options(keyword: str = "", limit: int = 20) -> str:
    """按名称检索供应商（id、名称、联系人、电话），建采购入库草稿时用于确定 supplierId。"""
    like = f"%{(keyword or '').strip()}%"
    rows = q_all(
        "SELECT id, supplier_name, supplier_code, contact, phone"
        " FROM wms_supplier WHERE del_flag = 0 AND status = 1"
        " AND (:kw = '%%' OR supplier_name LIKE :kw OR supplier_code LIKE :kw)"
        " ORDER BY (supplier_name = :exact) DESC, id LIMIT :lim",
        {"kw": like, "exact": (keyword or "").strip(), "lim": _limit(limit)},
    )
    items = [
        {
            "supplierId": int(r["id"]),
            "supplierName": r["supplier_name"],
            "supplierCode": r["supplier_code"],
            "contactPerson": r["contact"],
            "phone": r["phone"],
        }
        for r in rows
    ]
    return dumps({"kind": "supplier_options", "count": len(items), "items": items})


@tool
def query_customer_options(keyword: str = "", limit: int = 20) -> str:
    """按名称检索客户（id、名称、联系人、电话），建销售出库草稿时用于确定 customerId。"""
    like = f"%{(keyword or '').strip()}%"
    rows = q_all(
        "SELECT id, customer_name, customer_code, contact, phone"
        " FROM wms_customer WHERE del_flag = 0 AND status = 1"
        " AND (:kw = '%%' OR customer_name LIKE :kw OR customer_code LIKE :kw)"
        " ORDER BY (customer_name = :exact) DESC, id LIMIT :lim",
        {"kw": like, "exact": (keyword or "").strip(), "lim": _limit(limit)},
    )
    items = [
        {
            "customerId": int(r["id"]),
            "customerName": r["customer_name"],
            "customerCode": r["customer_code"],
            "contactPerson": r["contact"],
            "phone": r["phone"],
        }
        for r in rows
    ]
    return dumps({"kind": "customer_options", "count": len(items), "items": items})


@tool
def query_category_options(keyword: str = "", limit: int = 50) -> str:
    """检索商品分类（含层级与父级名称），返回 id、编码、名称、父级、排序。
    新建分类前用它确认父级是否存在、编码是否已被占用。

    参数：
    - keyword: 分类名称或编码关键字，可空表示全部（最多 50 条）。
    """
    like = f"%{(keyword or '').strip()}%"
    rows = q_all(
        "SELECT c.id, c.category_code, c.category_name, c.parent_id, c.order_num, c.status,"
        " p.category_name AS parent_name, p.category_code AS parent_code"
        " FROM wms_category c LEFT JOIN wms_category p ON p.id = c.parent_id"
        " WHERE c.del_flag = 0"
        " AND (:kw = '%%' OR c.category_code LIKE :kw OR c.category_name LIKE :kw)"
        " ORDER BY c.parent_id, c.order_num, c.id LIMIT :lim",
        {"kw": like, "lim": _limit(limit, 50)},
    )
    items = [
        {
            "categoryId": int(r["id"]),
            "categoryCode": r["category_code"],
            "categoryName": r["category_name"],
            "parentId": int(r["parent_id"] or 0),
            "parentName": r["parent_name"],
            "parentCode": r["parent_code"],
            "orderNum": int(r["order_num"] or 0),
            "status": int(r["status"] or 0),
        }
        for r in rows
    ]
    return dumps({"kind": "category_options", "count": len(items), "items": items})


def _resolve_parent(conn: Connection, parent: Any) -> tuple[int, str]:
    """父级可以给 id、编码或名称；返回 (parent_id, parent_code)。空表示顶级分类。"""
    raw = str(parent or "").strip()
    if not raw or raw in ("0", "顶级", "无", "顶级分类"):
        return 0, ""
    if raw.isdigit():
        row = conn.execute(
            text("SELECT id, category_code FROM wms_category WHERE del_flag = 0 AND id = :v"),
            {"v": int(raw)},
        ).first()
    else:
        row = conn.execute(
            text(
                "SELECT id, category_code FROM wms_category WHERE del_flag = 0"
                " AND (category_code = :v OR category_name = :v)"
                " ORDER BY (category_code = :v) DESC, id LIMIT 1"
            ),
            {"v": raw},
        ).first()
    if not row:
        raise ValueError(f"父级分类不存在：{raw}（可先用 query_category_options 查现有分类）")
    return int(row[0]), str(row[1] or "")


def _next_category_code(conn: Connection, parent_id: int, parent_code: str) -> str:
    """按现有编码规则生成下一个编码：顶级 C001/C002…；子级 = 父编码 + 两位序号（C00101…）。"""
    if parent_id == 0:
        rows = conn.execute(
            text(
                "SELECT category_code FROM wms_category WHERE parent_id = 0"
                " AND category_code REGEXP '^C[0-9]{3}$'"
            )
        ).fetchall()
        used = {str(r[0])[1:] for r in rows}
        seq = 1
        while f"{seq:03d}" in used:
            seq += 1
        return f"C{seq:03d}"
    base = parent_code or "C000"
    rows = conn.execute(
        text(
            "SELECT category_code FROM wms_category WHERE parent_id = :pid"
            " AND category_code LIKE :pref"
        ),
        {"pid": parent_id, "pref": f"{base}%"},
    ).fetchall()
    used = {str(r[0])[len(base):] for r in rows if len(str(r[0])) > len(base)}
    seq = 1
    while f"{seq:02d}" in used:
        seq += 1
    return f"{base}{seq:02d}"


@tool
def create_category(
    category_name: str,
    parent: str = "",
    category_code: str = "",
    order_num: int | None = None,
    remark: str = "",
) -> str:
    """新建商品分类（创建后立即生效，可在「基础资料 → 商品分类」查看与修改）。

    参数：
    - category_name: 分类名称（必填），如「小家电」。
    - parent: 父级分类，可填父级 id / 编码 / 名称；留空表示顶级分类。
    - category_code: 分类编码，留空则按规则自动生成（顶级 C001，子级 父编码+两位序号）。
    - order_num: 排序号，留空取同级最大值 +1。
    - remark: 备注，可空。

    返回 JSON：成功 {"ok":true,"categoryId":..,"categoryCode":"c00103","categoryName":"小家电",...}；
    失败 {"ok":false,"message":"中文原因"}（如同名分类已存在、编码被占用）。
    """
    name = str(category_name or "").strip()
    if not name:
        return dumps({"ok": False, "message": "分类名称不能为空"})
    if len(name) > 64:
        return dumps({"ok": False, "message": "分类名称超过 64 个字符"})

    try:
        with tx() as conn:
            parent_id, parent_code = _resolve_parent(conn, parent)
            parent_name = ""
            if parent_id:
                prow = conn.execute(
                    text("SELECT category_name FROM wms_category WHERE id = :id"),
                    {"id": parent_id},
                ).first()
                parent_name = str(prow[0]) if prow else ""

            dup = conn.execute(
                text(
                    "SELECT id FROM wms_category WHERE del_flag = 0"
                    " AND parent_id = :pid AND category_name = :name LIMIT 1"
                ),
                {"pid": parent_id, "name": name},
            ).first()
            if dup:
                return dumps(
                    {
                        "ok": False,
                        "message": f"同一父级下已存在同名分类「{name}」（id={dup[0]}），未重复创建",
                    }
                )

            code = str(category_code or "").strip()
            if code:
                occupied = conn.execute(
                    text("SELECT id, category_name FROM wms_category WHERE category_code = :c LIMIT 1"),
                    {"c": code},
                ).first()
                if occupied:
                    return dumps(
                        {
                            "ok": False,
                            "message": f"分类编码 {code} 已被占用（{occupied[1]}，id={occupied[0]}），请换一个编码",
                        }
                    )
            else:
                code = _next_category_code(conn, parent_id, parent_code)

            if order_num is None:
                row = conn.execute(
                    text(
                        "SELECT IFNULL(MAX(order_num), 0) + 1 FROM wms_category"
                        " WHERE del_flag = 0 AND parent_id = :pid"
                    ),
                    {"pid": parent_id},
                ).first()
                order_num = int(row[0] or 1)

            conn.execute(
                text(
                    "INSERT INTO wms_category"
                    " (parent_id, category_code, category_name, order_num, status, remark, del_flag)"
                    " VALUES (:pid, :code, :name, :ord, 1, :remark, 0)"
                ),
                {
                    "pid": parent_id,
                    "code": code,
                    "name": name,
                    "ord": int(order_num),
                    "remark": str(remark or "").strip() or None,
                },
            )
            new_id = conn.execute(text("SELECT LAST_INSERT_ID() AS id")).first()[0]
    except ValueError as exc:
        return dumps({"ok": False, "message": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return dumps({"ok": False, "message": f"创建分类失败：{exc}"})

    return dumps(
        {
            "ok": True,
            "categoryId": int(new_id),
            "categoryCode": code,
            "categoryName": name,
            "parentId": parent_id,
            "parentName": parent_name or "（顶级分类）",
            "orderNum": int(order_num),
            "status": 1,
            "message": "分类已创建并立即生效，可在「基础资料 → 商品分类」查看或调整。",
            "_refs": [r for r in (refs.category_ref(code, name),) if r],
        }
    )


MASTER_TOOLS = [
    query_goods_options,
    query_location_options,
    query_warehouse_options,
    query_supplier_options,
    query_customer_options,
    query_category_options,
]
MASTER_WRITE_TOOLS = [create_category]