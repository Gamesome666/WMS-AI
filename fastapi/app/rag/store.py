"""向量库：文档切片 → 向量入库 → 余弦检索（全部落在 MySQL，无外部服务）。

表：
- `wms_kb_doc`   一份文档一行（doc_code 唯一，重复导入覆盖）
- `wms_kb_chunk` 切片 + embedding(JSON) + norm

IDF 表在重建时算一次，落在 `fastapi/data/kb_idf.json`；
查询时用同一份 IDF 加权，保证 query 与 document 在同一空间。
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.db import q_all, q_one, tx
from app.core.runtime_config import current as runtime
from app.rag import bge, embedding as emb
from app.rag import milvus_store as mv

CHUNK_SIZE = 420
CHUNK_OVERLAP = 80
IDF_PATH = Path(__file__).resolve().parents[2] / "data" / "kb_idf.json"

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


# --------------------------------------------------------------------------- #
# IDF 持久化
# --------------------------------------------------------------------------- #
def _load_idf() -> dict[str, float]:
    if not IDF_PATH.exists():
        return {}
    try:
        return json.loads(IDF_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save_idf(idf: dict[str, float]) -> None:
    IDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    IDF_PATH.write_text(json.dumps(idf, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------- #
# 切片
# --------------------------------------------------------------------------- #
def split_markdown(raw: str, title: str = "") -> list[dict[str, Any]]:
    """按标题切段，再按长度兜底切片；每片带上所属标题路径，便于回答时标注出处。"""
    lines = (raw or "").replace("\r\n", "\n").split("\n")
    blocks: list[dict[str, Any]] = []
    stack: list[tuple[int, str]] = []
    buf: list[str] = []

    def flush() -> None:
        body = "\n".join(buf).strip()
        if body:
            path = " > ".join(t for _, t in stack) or title
            blocks.append({"section": path, "text": body})
        buf.clear()

    in_code = False
    for line in lines:
        if line.strip().startswith("```"):
            in_code = not in_code
            buf.append(line)
            continue
        m = None if in_code else _HEADING_RE.match(line)
        if m:
            flush()
            level = len(m.group(1))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, m.group(2).strip()))
            buf.append(line)
        else:
            buf.append(line)
    flush()

    chunks: list[dict[str, Any]] = []
    for block in blocks:
        text_body = block["text"]
        section = block["section"]
        if len(text_body) <= CHUNK_SIZE:
            chunks.append({"section": section, "content": text_body})
            continue
        start = 0
        while start < len(text_body):
            piece = text_body[start : start + CHUNK_SIZE]
            chunks.append({"section": section, "content": piece.strip()})
            if start + CHUNK_SIZE >= len(text_body):
                break
            start += CHUNK_SIZE - CHUNK_OVERLAP
    return [c for c in chunks if c["content"]]


# --------------------------------------------------------------------------- #
# 入库
# --------------------------------------------------------------------------- #
def ingest_document(
    conn: Connection,
    *,
    doc_code: str,
    title: str,
    content: str,
    category: str = "sop",
    source_path: str | None = None,
    idf: dict[str, float] | None = None,
    model: str = "local-sparse-idf",
    source_type: str = "file",
    status: str = "published",
) -> dict[str, Any]:
    chunks = split_markdown(content, title)
    conn.execute(
        text(
            "INSERT INTO wms_kb_doc"
            " (doc_code, title, category, source_path, source_type, content, chunk_count,"
            "  version, status, enabled, del_flag)"
            " VALUES (:code, :title, :cat, :path, :stype, :body, :cnt, 1, :status, 1, 0)"
            " ON DUPLICATE KEY UPDATE title=VALUES(title), category=VALUES(category),"
            " source_path=VALUES(source_path), source_type=VALUES(source_type),"
            " content=VALUES(content), chunk_count=VALUES(chunk_count),"
            " version=version+1, status=VALUES(status), enabled=1, del_flag=0"
        ),
        {
            "code": doc_code,
            "title": title,
            "cat": category,
            "path": source_path,
            "stype": source_type,
            "body": content,
            "cnt": len(chunks),
            "status": status,
        },
    )
    doc_id = conn.execute(
        text("SELECT id FROM wms_kb_doc WHERE doc_code = :code"), {"code": doc_code}
    ).first()[0]
    conn.execute(text("DELETE FROM wms_kb_chunk WHERE doc_id = :d"), {"d": doc_id})

    for i, chunk in enumerate(chunks, start=1):
        body = f"{title}\n{chunk['section']}\n{chunk['content']}"
        vec, norm = emb.to_sparse(body, idf)
        if norm <= 0:
            continue
        conn.execute(
            text(
                "INSERT INTO wms_kb_chunk"
                " (doc_id, chunk_no, content, token_len, embedding_model, dim, norm, embedding)"
                " VALUES (:d, :no, :c, :len, :m, :dim, :norm, :vec)"
            ),
            {
                "d": doc_id,
                "no": i,
                "c": f"【{chunk['section']}】\n{chunk['content']}",
                "len": len(chunk["content"]),
                "m": model,
                "dim": len(vec),
                "norm": norm,
                "vec": emb.sparse_to_json(vec),
            },
        )
    return {
        "docCode": doc_code,
        "title": title,
        "category": category,
        "chunks": len(chunks),
        "docId": int(doc_id),
    }


def rebuild_from_paths(paths: Iterable[tuple[str, str]]) -> dict[str, Any]:
    """paths: [(doc_code, 绝对路径), …]。整库重建：先算 IDF，再逐篇入库。"""
    corpus: list[str] = []
    loaded: list[dict[str, Any]] = []
    for code, path in paths:
        p = Path(path)
        if not p.exists():
            continue
        raw = p.read_text(encoding="utf-8", errors="ignore")
        loaded.append({"code": code, "path": str(p), "raw": raw})
        corpus.append(raw)

    idf = emb.build_idf(corpus)
    _save_idf(idf)

    results: list[dict[str, Any]] = []
    codes = {code for code, _ in paths}
    with tx() as conn:
        for item in loaded:
            title = _first_heading(item["raw"]) or item["code"]
            category = _guess_category(item["code"])
            info = ingest_document(
                conn,
                doc_code=item["code"],
                title=title,
                content=item["raw"],
                category=category,
                source_path=item["path"],
                idf=idf,
                model="local-sparse-idf",
            )
            results.append(info)
        # 清理本次没再出现的文档（语料被移出知识库），避免旧切片继续被召回
        # 只清 source_type='file' 的：手工维护 / 页面上传的文档不该被「重建索引」连带删掉
        for row in conn.execute(
            text(
                "SELECT id, doc_code FROM wms_kb_doc "
                "WHERE del_flag = 0 AND IFNULL(source_type, 'file') = 'file'"
            )
        ).fetchall():
            if str(row[1]) in codes:
                continue
            conn.execute(text("DELETE FROM wms_kb_chunk WHERE doc_id = :d"), {"d": row[0]})
            conn.execute(
                text("UPDATE wms_kb_doc SET del_flag = 1, enabled = 0 WHERE id = :i"),
                {"i": row[0]},
            )

    # 写 Milvus（真向量）：整库替换，失败不影响 MySQL 侧（本地稀疏仍可检索）
    # 注意：向量库必须等于「MySQL 里所有可检索切片」，所以这里重新全量取一遍，
    # 否则手工维护 / 页面上传的文档会从向量库里消失，只剩文件类语料能命真向量。
    all_rows: list[dict[str, Any]] = []
    with tx() as conn:
        for r in conn.execute(
            text(
                "SELECT c.id, c.doc_id, d.doc_code, d.title, d.category, c.chunk_no, c.content "
                "FROM wms_kb_chunk c JOIN wms_kb_doc d ON d.id = c.doc_id "
                "WHERE d.enabled = 1 AND d.del_flag = 0 AND d.status = 'published' "
                "ORDER BY c.id"
            )
        ).fetchall():
            all_rows.append(
                {
                    "chunk_id": int(r[0]),
                    "doc_id": int(r[1]),
                    "doc_code": str(r[2]),
                    "title": str(r[3] or ""),
                    "category": str(r[4] or "doc"),
                    "chunk_no": int(r[5]),
                    "content": str(r[6]),
                }
            )
    vector_info: dict[str, Any] = {"engine": "local", "rows": 0}
    if all_rows and bge.available():
        try:
            dim = bge.dim()
            payload = []
            for i in range(0, len(all_rows), 64):
                batch = all_rows[i : i + 64]
                vectors = bge.encode_documents(
                    [f"{b['title']}\n{b['content']}" for b in batch]
                )
                for b, v in zip(batch, vectors):
                    payload.append({**b, "vector": v})
            written = mv.replace_all(payload, dim)
            vector_info = {
                "engine": "milvus",
                "rows": written,
                "dim": dim,
                "model": bge.info()["model"],
            }
        except Exception as exc:  # noqa: BLE001
            vector_info = {"engine": "milvus", "rows": 0, "error": str(exc)[:200]}

    return {
        "documents": results,
        "documentCount": len(results),
        "chunkCount": sum(r["chunks"] for r in results),
        "idfTerms": len(idf),
        "vector": vector_info,
    }


def _first_heading(raw: str) -> str:
    for line in (raw or "").split("\n"):
        m = _HEADING_RE.match(line)
        if m:
            return m.group(2).strip()
    return ""


def _guess_category(code: str) -> str:
    """按文档标题前缀判定类别；`sop` 在检索里享有加权（作业口径优先于工程说明）。"""
    if code.startswith("08") or "手册" in code or "规范" in code:
        return "sop"
    if "接口" in code or "契约" in code:
        return "api"
    if "数据库" in code or "设计" in code:
        return "design"
    if "运维" in code or "部署" in code:
        return "ops"
    if "常见" in code or "faq" in code.lower():
        return "faq"
    return "design"


# --------------------------------------------------------------------------- #
# 检索
# --------------------------------------------------------------------------- #
def search(query: str, top_k: int = 4, min_score: float = 0.15) -> list[dict[str, Any]]:
    """检索引擎调度：`sys_ai_setting.vector_store=milvus` 走真向量，否则走本地稀疏。"""
    rt = runtime()
    engine = str(rt.get("vector_store") or "milvus").lower()
    if engine == "milvus" and bge.available():
        try:
            hits = _search_milvus(query, top_k, min_score)
            if hits:
                return hits
        except Exception:  # noqa: BLE001 - Milvus 挂了自动降级，不让对话 500
            pass
    return _search_local(query, top_k, min_score)


def _search_milvus(query: str, top_k: int = 4, min_score: float = 0.15) -> list[dict[str, Any]]:
    """真向量检索：Milvus 召回候选 → BM25 重排（向量管"意思相近"，BM25 管"专有名词精确"）。

    1) bge 编码问题 → Milvus HNSW/COSINE 取 topN（默认 30，至少 top_k×6）
    2) 对候选重算 BM25（IDF 用重建时落盘的那份），归一化后与 cosine 加权
    3) 命中片段若把表格/步骤切断，拼上同文档下一片
    """
    rt = runtime()
    top_n = max(30, top_k * 6)
    uri = str(rt.get("milvus_uri") or "")
    candidates = mv.search(bge.encode_query(query), top_k=top_n, uri=uri)
    if not candidates:
        return []

    # 以 MySQL 为准：文档停用/转草稿/已删时，即使向量还没被回收也不许召回
    ids = [int(c["chunkId"]) for c in candidates if c.get("chunkId")]
    if ids:
        ph = ",".join(str(i) for i in ids)
        alive = {
            int(r["id"])
            for r in q_all(
                "SELECT c.id AS id FROM wms_kb_chunk c JOIN wms_kb_doc d ON d.id = c.doc_id"
                f" WHERE c.id IN ({ph}) AND d.enabled = 1 AND d.status = 'published'"
                " AND d.del_flag = 0",
                {},
            )
        }
        candidates = [c for c in candidates if int(c["chunkId"]) in alive]
        if not candidates:
            return []

    idf = _load_idf()
    q_terms = {t: w for t, w in emb.term_freq(query).items() if len(t) >= 2} or emb.term_freq(query)
    k1, b = 1.5, 0.75
    lengths = [sum(emb.term_freq(c["content"]).values()) or 1 for c in candidates]
    avgdl = sum(lengths) / len(lengths) or 1.0

    bm25_raw: list[float] = []
    for c, length in zip(candidates, lengths):
        tf = emb.term_freq(c["content"])
        s = 0.0
        for term in q_terms:
            f = tf.get(term, 0.0)
            if f <= 0:
                continue
            s += idf.get(term, 1.0) * (f * (k1 + 1)) / (f + k1 * (1 - b + b * length / avgdl))
        bm25_raw.append(s)
    max_bm25 = max(bm25_raw) or 1.0

    scored: list[dict[str, Any]] = []
    for c, raw in zip(candidates, bm25_raw):
        lex = raw / max_bm25
        cosine = float(c["cosine"])
        # 向量主导（0.6），BM25 纠偏（0.4）：语义召回 + 术语精确
        # 业务手册优先：同为"怎么操作"时，操作口径比架构说明更该排前面
        weight = 1.15 if (c["category"] or "") == "sop" else 1.0
        score = (0.6 * cosine + 0.4 * lex) * weight
        if score < min_score:
            continue
        scored.append(
            {
                "score": round(score, 4),
                "vectorScore": round(cosine, 4),
                "lexicalScore": round(lex, 4),
                "bm25": round(raw, 3),
                "chunkId": c["chunkId"],
                "docId": c["docId"],
                "docCode": c["docCode"],
                "docTitle": c["docTitle"],
                "category": c["category"],
                "chunkNo": c["chunkNo"],
                "content": c["content"],
                "engine": "milvus",
            }
        )
    scored.sort(key=lambda x: x["score"], reverse=True)
    return _expand_neighbors(scored[: max(1, min(20, top_k))])


def _search_local(query: str, top_k: int = 4, min_score: float = 0.15) -> list[dict[str, Any]]:
    """本地混合检索（降级路径）：BM25（精确词命中） + 稀疏向量余弦（近义/上下文）。

    只用向量时，"入库单怎么审核"与"出库单怎么审核"几乎同分；
    只用 BM25 时，换个说法（"单据怎么批"）就召回不到。
    两者按 0.6 / 0.4 融合，并把 BM25 原始分按本轮最大值归一化后再相加。
    """
    q = (query or "").strip()
    if not q:
        return []
    idf = _load_idf()
    qvec, qnorm = emb.to_sparse(q, idf)
    if qnorm <= 0:
        return []

    q_terms = {t: w for t, w in emb.term_freq(q).items() if len(t) >= 2}
    if not q_terms:
        q_terms = emb.term_freq(q)

    rows = q_all(
        "SELECT c.id, c.chunk_no, c.content, c.embedding, c.embedding_model,"
        " d.title, d.doc_code, d.category"
        " FROM wms_kb_chunk c JOIN wms_kb_doc d ON d.id = c.doc_id"
        " WHERE d.enabled = 1 AND d.del_flag = 0 AND d.status = 'published'",
        {},
    )
    if not rows:
        return []

    k1, b = 1.5, 0.75
    prepared: list[dict[str, Any]] = []
    total_len = 0
    for r in rows:
        text_body = r["content"] or ""
        tf = emb.term_freq(text_body)
        length = sum(tf.values()) or 1
        total_len += length
        prepared.append({"row": r, "tf": tf, "len": length, "text": text_body})
    avgdl = (total_len / len(prepared)) or 1.0

    bm25_raw: list[float] = []
    for d in prepared:
        s = 0.0
        for term, _w in q_terms.items():
            f = d["tf"].get(term, 0.0)
            if f <= 0:
                continue
            s += idf.get(term, 1.0) * (f * (k1 + 1)) / (
                f + k1 * (1 - b + b * d["len"] / avgdl)
            )
        bm25_raw.append(s)
    max_bm25 = max(bm25_raw) or 1.0

    scored: list[dict[str, Any]] = []
    for d, raw in zip(prepared, bm25_raw):
        r = d["row"]
        dvec = emb.sparse_from_json(r["embedding"])
        vec_score = emb.sparse_cosine(qvec, dvec) if dvec else 0.0
        lex_score = raw / max_bm25
        weight = 1.2 if (r["category"] or "") == "sop" else 1.0  # 操作手册优先级更高
        final = (0.6 * lex_score + 0.4 * vec_score) * weight
        if final < min_score:
            continue
        scored.append(
            {
                "score": round(final, 4),
                "bm25": round(raw, 3),
                "lexicalScore": round(lex_score, 4),
                "vectorScore": round(vec_score, 4),
                "chunkId": int(r["id"]),
                "docCode": r["doc_code"],
                "docTitle": r["title"],
                "category": r["category"],
                "chunkNo": int(r["chunk_no"]),
                "content": d["text"],
            }
        )
    scored.sort(key=lambda x: x["score"], reverse=True)
    top = scored[: max(1, min(20, top_k))]
    return _expand_neighbors(top)


def _expand_neighbors(hits: list[dict[str, Any]], radius: int = 1) -> list[dict[str, Any]]:
    """命中片段若是表格/步骤被切断，把同文档相邻片段拼上，避免回答"后续被截断"。"""
    for hit in hits:
        try:
            neighbours = q_all(
                "SELECT chunk_no, content FROM wms_kb_chunk"
                " WHERE doc_id = (SELECT doc_id FROM wms_kb_chunk WHERE id = :cid)"
                " AND chunk_no > :no AND chunk_no <= :hi ORDER BY chunk_no",
                {"cid": hit["chunkId"], "no": hit["chunkNo"], "hi": hit["chunkNo"] + radius},
            )
        except Exception:  # noqa: BLE001
            neighbours = []
        if neighbours:
            extra = "\n".join(str(n["content"]) for n in neighbours)
            hit["content"] = f"{hit['content']}\n{extra}"
            hit["expanded"] = len(neighbours)
    return hits


def kb_stats() -> dict[str, Any]:
    doc = q_one(
        "SELECT COUNT(*) AS cnt FROM wms_kb_doc WHERE del_flag = 0 AND enabled = 1", {}
    )
    chunk = q_one("SELECT COUNT(*) AS cnt FROM wms_kb_chunk", {})
    model = q_one(
        "SELECT embedding_model AS m, dim AS d FROM wms_kb_chunk ORDER BY id DESC LIMIT 1", {}
    )
    return {
        "docCount": int((doc or {}).get("cnt") or 0),
        "chunkCount": int((chunk or {}).get("cnt") or 0),
        "dim": int((model or {}).get("d") or 0),
        "vocab": len(_load_idf()),
        "model": (model or {}).get("m") or "local-sparse-idf",
        "engine": emb.stats(),
        "vectorStore": _engine_name(),
        "milvus": mv.ping(),
        "embedding": bge.info() if bge.available() else {"available": False},
        "milvusRows": mv.count(),
    }


def _engine_name() -> str:
    """当前生效的检索引擎：milvus（真向量）/ local（本地稀疏降级）。"""
    try:
        rt = runtime()
        if str(rt.get("vector_store") or "milvus").lower() == "milvus" and bge.available():
            return "milvus"
    except Exception:  # noqa: BLE001
        pass
    return "local"


def list_docs() -> list[dict[str, Any]]:
    return q_all(
        "SELECT d.id, d.doc_code AS docCode, d.title, d.category, d.source_path AS sourcePath,"
        " d.source_type AS sourceType,"
        " GREATEST(CHAR_LENGTH(IFNULL(d.content,'')),"
        "   IFNULL((SELECT SUM(CHAR_LENGTH(c.content)) FROM wms_kb_chunk c WHERE c.doc_id = d.id), 0)"
        " ) AS contentChars,"
        " d.chunk_count AS chunkCount, d.version, d.status, d.enabled,"
        " d.create_time AS createTime, d.update_time AS updateTime"
        " FROM wms_kb_doc d WHERE d.del_flag = 0"
        " ORDER BY d.status = 'published' DESC, d.id",
        {},
    )


# --------------------------------------------------------------------------- #
# L1 · 知识库自助管理（页面增删改 / 单篇增量重建 / 切片预览）
# --------------------------------------------------------------------------- #
def _row_to_doc(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    return {
        "id": int(row["id"]),
        "docCode": row["doc_code"],
        "title": row["title"],
        "category": row["category"],
        "sourcePath": row.get("source_path"),
        "sourceType": row.get("source_type") or "file",
        "version": int(row.get("version") or 1),
        "status": row.get("status") or "published",
        "enabled": int(row.get("enabled") or 0),
        "chunkCount": int(row.get("chunk_count") or 0),
        "createTime": str(row.get("create_time") or ""),
        "updateTime": str(row.get("update_time") or ""),
    }


def get_doc(doc_id: int) -> dict[str, Any] | None:
    """读一篇文档（含正文）；历史文件导入的文档正文可能为空，此时回落到 source_path。"""
    row = q_one(
        "SELECT id, doc_code, title, category, source_path, source_type, content, version,"
        " status, enabled, chunk_count, create_time, update_time"
        " FROM wms_kb_doc WHERE id = :i AND del_flag = 0",
        {"i": doc_id},
    )
    out = _row_to_doc(row)
    if not out:
        return None
    body = (row or {}).get("content") or ""
    if not body and row and row.get("source_path"):
        p = Path(str(row["source_path"]))
        if p.exists():
            body = p.read_text(encoding="utf-8", errors="ignore")
    out["content"] = body
    out["contentFromFile"] = not (row or {}).get("content") and bool(body)
    return out


def save_doc(payload: dict[str, Any]) -> dict[str, Any]:
    """新建或按 doc_code 覆盖一篇文档，并立即重建该篇切片。

    payload: {docCode?, title, category?, content, sourceType?, status?, publishNow?}
    - docCode 为空时自动生成 `kb-<时间戳>`；
    - publishNow=True 才切片入库；草稿只存正文。
    """
    content = str(payload.get("content") or "")
    title = str(payload.get("title") or "").strip()
    if not content.strip():
        raise ValueError("正文不能为空")
    if not title:
        title = _first_heading(content) or "未命名知识"
    doc_code = str(payload.get("docCode") or "").strip() or f"kb-{int(time.time())}"
    category = str(payload.get("category") or "sop").strip() or "sop"
    source_type = str(payload.get("sourceType") or "manual").strip() or "manual"
    publish_now = bool(payload.get("publishNow", True))
    status = "published" if publish_now else "draft"

    with tx() as conn:
        info = ingest_document(
            conn,
            doc_code=doc_code,
            title=title,
            content=content,
            category=category,
            source_path=payload.get("sourcePath"),
            idf=_load_idf(),
            source_type=source_type,
            status=status,
        )
    doc_id = int(info["docId"])
    if not publish_now:
        # 草稿：正文已落库，但不参与检索 → 清掉切片
        _purge_doc_chunks(doc_id)
        return {"ok": True, "doc": get_doc(doc_id), "vector": {"engine": "none", "rows": 0}}

    vec = _sync_doc_vector([doc_id], doc_code, title, category)
    return {"ok": True, "doc": get_doc(doc_id), "chunks": info["chunks"], "vector": vec}


def update_doc(doc_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """编辑正文/标题/分类：整篇重切 + 重新编码 + Milvus 局部替换。"""
    old = get_doc(doc_id)
    if not old:
        raise ValueError(f"文档 {doc_id} 不存在")
    merged = {
        "docCode": old["docCode"],
        "title": payload.get("title") or old["title"],
        "category": payload.get("category") or old["category"],
        "content": payload.get("content") or old["content"],
        "sourceType": payload.get("sourceType") or old["sourceType"],
        "sourcePath": old["sourcePath"],
        "publishNow": bool(payload.get("publishNow", True)),
    }
    return save_doc(merged)


def set_doc_status(doc_id: int, status: str) -> dict[str, Any]:
    """发布/停用。停用会同时清空切片与向量，确保不再被召回。"""
    status = (status or "").strip().lower()
    if status not in ("published", "draft", "disabled"):
        raise ValueError("status 只能是 published / draft / disabled")
    doc = get_doc(doc_id)
    if not doc:
        raise ValueError(f"文档 {doc_id} 不存在")
    if status == "published":
        if not (doc.get("content") or "").strip():
            raise ValueError("正文为空，无法发布")
        with tx() as conn:
            info = ingest_document(
                conn,
                doc_code=doc["docCode"],
                title=doc["title"],
                content=doc["content"],
                category=doc["category"],
                source_path=doc["sourcePath"],
                idf=_load_idf(),
                source_type=doc["sourceType"],
                status="published",
            )
        vec = _sync_doc_vector([doc_id], doc["docCode"], doc["title"], doc["category"])
        return {"ok": True, "doc": get_doc(doc_id), "chunks": info["chunks"], "vector": vec}

    _purge_doc_chunks(doc_id)
    with tx() as conn:
        conn.execute(
            text("UPDATE wms_kb_doc SET status = :s, enabled = 0, chunk_count = 0 WHERE id = :i"),
            {"s": status, "i": doc_id},
        )
    return {"ok": True, "doc": get_doc(doc_id)}


def delete_doc(doc_id: int) -> dict[str, Any]:
    """软删 + 清切片 + 删向量。"""
    doc = get_doc(doc_id)
    if not doc:
        raise ValueError(f"文档 {doc_id} 不存在")
    _purge_doc_chunks(doc_id)
    with tx() as conn:
        conn.execute(
            text("UPDATE wms_kb_doc SET del_flag = 1, enabled = 0, status = 'disabled' WHERE id = :i"),
            {"i": doc_id},
        )
    return {"ok": True, "docId": doc_id, "docCode": doc["docCode"]}


def reindex_doc(doc_id: int) -> dict[str, Any]:
    """单篇增量重建（显示层入口：重建本篇）。"""
    return set_doc_status(doc_id, "published")


def doc_chunks(doc_id: int) -> list[dict[str, Any]]:
    return q_all(
        "SELECT id, chunk_no AS chunkNo, content, token_len AS tokenLen, dim"
        " FROM wms_kb_chunk WHERE doc_id = :d ORDER BY chunk_no",
        {"d": doc_id},
    )


def _purge_doc_chunks(doc_id: int) -> int:
    rows = q_all("SELECT id FROM wms_kb_chunk WHERE doc_id = :d", {"d": doc_id})
    ids = [int(r["id"]) for r in rows]
    with tx() as conn:
        conn.execute(text("DELETE FROM wms_kb_chunk WHERE doc_id = :d"), {"d": doc_id})
        conn.execute(
            text("UPDATE wms_kb_doc SET chunk_count = 0 WHERE id = :i"),
            {"i": doc_id},
        )
    if ids:
        try:
            mv.delete_ids(ids)
        except Exception as exc:  # noqa: BLE001
            print(f"[kb] milvus delete failed: {exc}")
    return len(ids)


def _sync_doc_vector(
    doc_ids: list[int], doc_code: str, title: str, category: str
) -> dict[str, Any]:
    """把刚写入的切片同步进 Milvus（只动本文档，不清库）。"""
    if not bge.available():
        return {"engine": "local", "rows": 0, "reason": "bge 不可用"}
    rows: list[dict[str, Any]] = []
    for doc_id in doc_ids:
        for r in q_all(
            "SELECT id, chunk_no, content FROM wms_kb_chunk WHERE doc_id = :d ORDER BY chunk_no",
            {"d": doc_id},
        ):
            rows.append(
                {
                    "chunk_id": int(r["id"]),
                    "doc_id": int(doc_id),
                    "doc_code": doc_code,
                    "title": title,
                    "category": category,
                    "chunk_no": int(r["chunk_no"]),
                    "content": str(r["content"]),
                }
            )
    if not rows:
        return {"engine": "milvus", "rows": 0}
    try:
        dim = bge.dim()
        payload = []
        for i in range(0, len(rows), 64):
            batch = rows[i : i + 64]
            vectors = bge.encode_documents([f"{b['title']}\n{b['content']}" for b in batch])
            payload.extend({**b, "vector": v} for b, v in zip(batch, vectors))
        written = mv.upsert(payload, dim)
        return {"engine": "milvus", "rows": written, "dim": dim, "model": bge.info()["model"]}
    except Exception as exc:  # noqa: BLE001
        return {"engine": "milvus", "rows": 0, "error": str(exc)[:200]}

