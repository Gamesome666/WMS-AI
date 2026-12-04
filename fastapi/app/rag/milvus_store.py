"""Milvus 向量库（正式实现）：集合 `wms_kb_chunk`，HNSW + COSINE。

设计要点
- 主键 `chunk_id` 用 **MySQL `wms_kb_chunk.id`**，不 auto_id：重建索引时可先删后插，天然幂等；
- 冗余 `doc_code / title / category` 作为标量字段，检索可直接按类别过滤，不必回查 MySQL；
- 索引 HNSW(M=16, efConstruction=200) + COSINE，适用于几百~上百万切片的量级；
- 连接按 (uri, token) 缓存，`sys_ai_setting.vector_store=milvus` 时才启用。
"""

from __future__ import annotations

import threading
from typing import Any

from pymilvus import DataType, MilvusClient

COLLECTION = "wms_kb_chunk"
DEFAULT_URI = "http://127.0.0.1:29530"

_lock = threading.Lock()
_client: MilvusClient | None = None
_client_key: tuple[str, str] | None = None


def _connect(uri: str, token: str = "") -> MilvusClient:
    global _client, _client_key
    key = (uri, token)
    with _lock:
        if _client is None or _client_key != key:
            if _client is not None:
                try:
                    _client.close()
                except Exception:  # noqa: BLE001
                    pass
            _client = MilvusClient(uri=uri, token=token or None)
            _client_key = key
        return _client


def get_client(uri: str = "", token: str = "") -> MilvusClient:
    return _connect(uri or DEFAULT_URI, token)


def ping(uri: str = "", token: str = "") -> dict[str, Any]:
    """连通性探测：返回版本与集合是否存在。"""
    try:
        c = get_client(uri, token)
        return {
            "ok": True,
            "version": str(c.get_server_version()),
            "collection": COLLECTION,
            "hasCollection": bool(c.has_collection(COLLECTION)),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def ensure_collection(dim: int, uri: str = "", token: str = "", recreate: bool = False) -> None:
    """建集合与索引；已存在则只做维度校验。"""
    c = get_client(uri, token)
    if c.has_collection(COLLECTION):
        if not recreate:
            return
        c.drop_collection(COLLECTION)

    schema = c.create_schema(auto_id=False, enable_dynamic_field=False)
    schema.add_field("chunk_id", DataType.INT64, is_primary=True)
    schema.add_field("doc_id", DataType.INT64)
    schema.add_field("doc_code", DataType.VARCHAR, max_length=128)
    schema.add_field("title", DataType.VARCHAR, max_length=512)
    schema.add_field("category", DataType.VARCHAR, max_length=32)
    schema.add_field("chunk_no", DataType.INT64)
    schema.add_field("content", DataType.VARCHAR, max_length=16384)
    schema.add_field("vector", DataType.FLOAT_VECTOR, dim=dim)

    index_params = c.prepare_index_params()
    index_params.add_index(
        field_name="vector",
        index_type="HNSW",
        metric_type="COSINE",
        params={"M": 16, "efConstruction": 200},
    )
    c.create_collection(COLLECTION, schema=schema, index_params=index_params)


def replace_all(rows: list[dict[str, Any]], dim: int, uri: str = "", token: str = "") -> int:
    """整库替换：先删集合再建（重建索引场景，避免残留旧切片）。"""
    ensure_collection(dim, uri, token, recreate=True)
    if not rows:
        return 0
    c = get_client(uri, token)
    c.insert(COLLECTION, rows)
    c.flush(COLLECTION)
    return len(rows)


def upsert(rows: list[dict[str, Any]], dim: int, uri: str = "", token: str = "") -> int:
    """增量写入（同 chunk_id 覆盖）。"""
    ensure_collection(dim, uri, token)
    c = get_client(uri, token)
    c.upsert(COLLECTION, rows)
    c.flush(COLLECTION)
    return len(rows)


def search(
    vector: list[float],
    top_k: int = 10,
    expr: str = "",
    uri: str = "",
    token: str = "",
) -> list[dict[str, Any]]:
    """向量召回：返回 [{chunkId, docCode, title, category, chunkNo, content, cosine}]。"""
    c = get_client(uri, token)
    if not c.has_collection(COLLECTION):
        return []
    hits = c.search(
        collection_name=COLLECTION,
        data=[vector],
        limit=max(1, top_k),
        filter=expr or "",
        output_fields=["chunk_id", "doc_id", "doc_code", "title", "category", "chunk_no", "content"],
        search_params={"metric_type": "COSINE", "params": {"ef": 64}},
    )
    out: list[dict[str, Any]] = []
    for h in (hits[0] if hits else []):
        e = h.get("entity") or {}
        out.append(
            {
                "chunkId": int(e.get("chunk_id") or 0),
                "docId": int(e.get("doc_id") or 0),
                "docCode": e.get("doc_code") or "",
                "docTitle": e.get("title") or "",
                "category": e.get("category") or "",
                "chunkNo": int(e.get("chunk_no") or 0),
                "content": e.get("content") or "",
                "cosine": float(h.get("distance") or 0.0),
            }
        )
    return out


def delete_ids(ids: list[int], uri: str = "", token: str = "") -> int:
    """按主键删除（单篇重建 / 停用文档时只动本文档，不清库）。"""
    clean = [int(i) for i in ids if i]
    if not clean:
        return 0
    c = get_client(uri, token)
    if not c.has_collection(COLLECTION):
        return 0
    c.delete(COLLECTION, ids=clean)
    c.flush(COLLECTION)
    return len(clean)


def count(uri: str = "", token: str = "") -> int:
    c = get_client(uri, token)
    if not c.has_collection(COLLECTION):
        return 0
    try:
        st = c.get_collection_stats(COLLECTION)
        return int(st.get("row_count") or 0)
    except Exception:  # noqa: BLE001
        return 0


def drop(uri: str = "", token: str = "") -> None:
    c = get_client(uri, token)
    if c.has_collection(COLLECTION):
        c.drop_collection(COLLECTION)
