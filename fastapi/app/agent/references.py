"""AI 回答的可跳转实体（references）：契约 10.2「二期新增」的严格实现。

数据来源只有一个：**工具返回值里的结构化字段**。
工具在紧凑 JSON 里带上 `_ref`（单个）或 `_refs`（数组）提示，例如：

    {"goodsCode":"G10001",
     "_ref":{"type":"goods","label":"65W 氮化镓充电器 G10001",
             "path":"/base/goods","query":{"keyword":"G10001"}}}

主管 / 汇总阶段把本轮所有工具（含技能内部并行调用的工具）产出的提示收集起来，
按契约做**白名单校验 + 去重 + 8 条上限**，最后在 SSE 的 `references` 事件与
`ai_message.references_json` 中输出。

铁律：
- `path` 只能取真实菜单路径（ALLOWED_PATHS），伪造路径一律丢弃；
- `query` 只允许 ALLOWED_QUERY_KEYS，`tab` 只允许 low/over/expiring；
- 最多 8 条，按出现顺序，同 `type+label` 去重。
"""

from __future__ import annotations

import json
from contextvars import ContextVar, Token
from typing import Any, Iterable

from app.core.db import dumps

MAX_ITEMS = 8
MAX_LABEL = 80
MAX_VALUE = 64

# 真实菜单路径白名单（与前端路由一一对应，禁止臆造）
ALLOWED_PATHS: tuple[str, ...] = (
    "/base/category",
    "/base/goods",
    "/base/warehouse",
    "/base/location",
    "/base/supplier",
    "/base/customer",
    "/order/inbound",
    "/order/outbound",
    "/stock/list",
    "/stock/flow",
    "/stock/transfer",
    "/stock/adjust",
    "/stock/check",
    "/stock/freeze",
    "/alert/list",
    "/board/index",
)

ALLOWED_QUERY_KEYS: tuple[str, ...] = (
    "keyword",
    "orderNo",
    "goodsId",
    "warehouseId",
    "status",
    "source",
    "tab",
)

ALLOWED_TABS: tuple[str, ...] = ("low", "over", "expiring")


# --------------------------------------------------------------------------- #
# 单个引用：构造 + 校验
# --------------------------------------------------------------------------- #
def _ref(type_: str, label: str, path: str, query: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"type": type_, "label": label, "path": path, "query": query or {}}


def normalize(raw: Any) -> dict[str, Any] | None:
    """把工具给出的提示规范化为合法引用；不合法返回 None（宁缺勿滥）。"""
    if not isinstance(raw, dict):
        return None
    type_ = str(raw.get("type") or "").strip()[:32]
    label = str(raw.get("label") or "").strip()[:MAX_LABEL]
    path = str(raw.get("path") or "").strip()
    if not type_ or not label or path not in ALLOWED_PATHS:
        return None

    query: dict[str, str] = {}
    raw_query = raw.get("query")
    if isinstance(raw_query, dict):
        for key, value in raw_query.items():
            key = str(key)
            if key not in ALLOWED_QUERY_KEYS:
                continue
            if value is None:
                continue
            text = str(value).strip()
            if not text:
                continue
            if key == "tab" and text not in ALLOWED_TABS:
                continue
            query[key] = text[:MAX_VALUE]
    return {"type": type_, "label": label, "path": path, "query": query}


# --------------------------------------------------------------------------- #
# 常用引用构造器（工具里直接用，保证 path / query 永远合法）
# --------------------------------------------------------------------------- #
def goods_ref(goods_code: Any, goods_name: Any = "") -> dict[str, Any]:
    code = str(goods_code or "").strip()
    name = str(goods_name or "").strip()
    label = f"{name} {code}".strip() or code
    return _ref("goods", label, "/base/goods", {"keyword": code})


def goods_id_ref(goods_id: Any, goods_name: Any = "") -> dict[str, Any]:
    return _ref("goods", str(goods_name or f"商品 {goods_id}"), "/base/goods", {"goodsId": goods_id})


def warehouse_ref(warehouse_name: Any = "", warehouse_id: Any = None) -> dict[str, Any]:
    if warehouse_id:
        return _ref("warehouse", str(warehouse_name or f"仓库 {warehouse_id}"), "/base/warehouse", {"warehouseId": warehouse_id})
    return _ref("warehouse", str(warehouse_name) or "仓库管理", "/base/warehouse", {"keyword": warehouse_name})


def location_ref(location_code: Any) -> dict[str, Any]:
    code = str(location_code or "").strip()
    return _ref("location", f"库位 {code}", "/base/location", {"keyword": code})


def stock_ref(location_code: Any) -> dict[str, Any]:
    code = str(location_code or "").strip()
    return _ref("stock", f"{code} 实时库存", "/stock/list", {"keyword": code})


def flow_ref(keyword: Any, label: Any = "") -> dict[str, Any]:
    text = str(keyword or "").strip()
    return _ref("flow", str(label or f"{text} 库存流水"), "/stock/flow", {"keyword": text})


def category_ref(code: Any, name: Any = "") -> dict[str, Any] | None:
    """商品分类引用：点开直达「基础资料 → 商品分类」并按编码过滤。"""
    key = str(code or "").strip()
    if not key:
        return None
    label = f"{name} {key}".strip() if name else f"分类 {key}"
    return _ref("category", label, "/base/category", {"keyword": key})


def supplier_ref(supplier_name: Any) -> dict[str, Any]:
    name = str(supplier_name or "").strip()
    return _ref("supplier", f"供应商 {name}", "/base/supplier", {"keyword": name})


def customer_ref(customer_name: Any) -> dict[str, Any]:
    name = str(customer_name or "").strip()
    return _ref("customer", f"客户 {name}", "/base/customer", {"keyword": name})


def inbound_ref(order_no: Any) -> dict[str, Any]:
    no = str(order_no or "").strip()
    return _ref("inbound", f"入库单 {no}", "/order/inbound", {"orderNo": no})


def outbound_ref(order_no: Any) -> dict[str, Any]:
    no = str(order_no or "").strip()
    return _ref("outbound", f"出库单 {no}", "/order/outbound", {"orderNo": no})


def transfer_ref(order_no: Any) -> dict[str, Any]:
    no = str(order_no or "").strip()
    return _ref("transfer", f"移库单 {no}", "/stock/transfer", {"orderNo": no})


def adjust_ref(order_no: Any) -> dict[str, Any]:
    no = str(order_no or "").strip()
    return _ref("adjust", f"调整单 {no}", "/stock/adjust", {"orderNo": no})


def check_ref(order_no: Any) -> dict[str, Any]:
    no = str(order_no or "").strip()
    return _ref("check", f"盘点单 {no}", "/stock/check", {"orderNo": no})


def freeze_ref(order_no: Any) -> dict[str, Any]:
    no = str(order_no or "").strip()
    return _ref("freeze", f"冻结单 {no}", "/stock/freeze", {"orderNo": no})


_ALERT_LABEL = {"low": "低库存预警", "over": "超储预警", "expiring": "临期预警"}


def alert_ref(tab: str) -> dict[str, Any]:
    key = str(tab or "").strip()
    if key not in ALLOWED_TABS:
        raise ValueError(f"非法预警 tab：{key}")
    return _ref(f"alert-{key}", _ALERT_LABEL[key], "/alert/list", {"tab": key})


def board_ref(label: str = "库存看板") -> dict[str, Any]:
    return _ref("board", label, "/board/index", {})


# --------------------------------------------------------------------------- #
# 从工具返回值里提取提示
# --------------------------------------------------------------------------- #
def extract(payload: Any, limit: int = 4) -> list[dict[str, Any]]:
    """深度遍历工具返回的 JSON 结构，按出现顺序收集 `_ref` / `_refs`。"""
    found: list[dict[str, Any]] = []

    def walk(node: Any, depth: int) -> None:
        if len(found) >= limit or depth > 4:
            return
        if isinstance(node, dict):
            single = node.get("_ref")
            if isinstance(single, dict) and len(found) < limit:
                found.append(single)
            many = node.get("_refs")
            if isinstance(many, list):
                for item in many:
                    if len(found) >= limit:
                        break
                    if isinstance(item, dict):
                        found.append(item)
            for key, value in node.items():
                if key in ("_ref", "_refs"):
                    continue
                walk(value, depth + 1)
        elif isinstance(node, list):
            for item in node[:20]:
                walk(item, depth + 1)

    walk(payload, 0)
    return found[:limit]


def from_text(raw: Any, limit: int = 4) -> list[dict[str, Any]]:
    """工具返回的是 JSON 字符串时先解析再提取；解析失败返回空。"""
    if isinstance(raw, (dict, list)):
        return extract(raw, limit)
    if not isinstance(raw, str):
        return []
    text = raw.strip()
    if not text or text[0] not in "{[":
        return []
    try:
        data = json.loads(text)
    except Exception:  # noqa: BLE001
        return []
    return extract(data, limit)


# --------------------------------------------------------------------------- #
# 收集器
# --------------------------------------------------------------------------- #
class ReferenceCollector:
    """按出现顺序收集引用：白名单校验 → type+label 去重 → 最多 8 条。"""

    def __init__(self, max_items: int = MAX_ITEMS) -> None:
        self.max_items = max_items
        self._items: list[dict[str, Any]] = []
        self._seen: set[tuple[str, str]] = set()

    def add(self, raw: Any) -> bool:
        item = normalize(raw)
        if item is None:
            return False
        key = (item["type"], item["label"])
        if key in self._seen:
            return False
        if len(self._items) >= self.max_items:
            return False
        self._seen.add(key)
        self._items.append(item)
        return True

    def add_many(self, raws: Iterable[Any]) -> int:
        added = 0
        for raw in raws:
            if self.add(raw):
                added += 1
        return added

    def add_from_payload(self, payload: Any, limit: int = 4) -> int:
        return self.add_many(from_text(payload, limit))

    def items(self) -> list[dict[str, Any]]:
        return list(self._items)

    def event(self) -> dict[str, Any]:
        return {"items": self.items()}

    def to_json(self) -> str:
        return dumps(self.event())

    def __len__(self) -> int:
        return len(self._items)


# --------------------------------------------------------------------------- #
# 上下文：一轮对话共享一个收集器（asyncio.to_thread 会继承上下文，但写入都在事件循环里做）
# --------------------------------------------------------------------------- #
_ACTIVE: ContextVar[ReferenceCollector | None] = ContextVar("wms_agent_references", default=None)


def activate(collector: ReferenceCollector) -> Token:
    return _ACTIVE.set(collector)


def deactivate(token: Token) -> None:
    try:
        _ACTIVE.reset(token)
    except Exception:  # noqa: BLE001 - 上下文错配时忽略，避免影响对话收尾
        pass


def current() -> ReferenceCollector | None:
    return _ACTIVE.get()


def capture(payload: Any, limit: int = 4) -> None:
    """工具 / 技能产出结果时顺手登记提示；没有激活收集器时是空操作。"""
    collector = _ACTIVE.get()
    if collector is None:
        return
    collector.add_from_payload(payload, limit)
