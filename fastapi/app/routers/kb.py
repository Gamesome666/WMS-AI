"""知识库管理接口（管理员「AI 设置 → 知识库」页的数据源）。

检索与统计
- GET  /api/agent/kb/stats        统计：文档/切片/维度/向量模型/引擎
- GET  /api/agent/kb/search       检索测试（?q=&topK=）

文档清单
- GET  /api/agent/kb/docs                    列表
- GET  /api/agent/kb/docs/{id}               详情（含正文）
- POST /api/agent/kb/docs                    新建（正文手写 / 粘贴）
- PUT  /api/agent/kb/docs/{id}               编辑（整篇重切 + 向量局部替换）
- DELETE /api/agent/kb/docs/{id}             删除（软删 + 清切片 + 删向量）
- POST /api/agent/kb/docs/{id}/status        发布 / 停用 / 转草稿
- POST /api/agent/kb/docs/{id}/reindex       重建本篇
- GET  /api/agent/kb/docs/{id}/chunks        切片预览

其他
- POST /api/agent/kb/upload      上传 .md/.txt/.csv（有 pypdf/python-docx 时也支持 .pdf/.docx）
- POST /api/agent/kb/rebuild     全量重建（扫描 docs/*.md 与 README.md）
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, File, Query, UploadFile

from app.core.runtime_config import current
from app.rag import store as kb

router = APIRouter(prefix="/api/agent/kb", tags=["kb"])

# 语料来源：项目文档 + README（相对 fastapi/ 的上一级）
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DOC_DIRS = [PROJECT_ROOT / "docs"]
DOC_FILES = [PROJECT_ROOT / "README.md"]

CATEGORIES = ("sop", "rule", "faq", "report")


def _collect() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for d in DOC_DIRS:
        if not d.exists():
            continue
        for p in sorted(d.glob("*.md")):
            # 00 提示词笔记 / 07 源码讲解 / 09 本实现的说明，都是开发者视角，不进业务知识库
            if p.stem.startswith(("00-", "07-", "09-")):
                continue
            items.append((p.stem, str(p)))
    for f in DOC_FILES:
        if f.exists():
            items.append(("readme", str(f)))
    return items


# --------------------------------------------------------------------------- #
# 统计 / 检索
# --------------------------------------------------------------------------- #
@router.get("/stats")
def stats() -> dict[str, Any]:
    rt = current()
    data = kb.kb_stats()
    data["ragEnabled"] = rt.flag("rag_enabled", True)
    data["topK"] = int(rt.number("rag_top_k", 4))
    data["minScore"] = rt.number("rag_min_score", 0.18)
    data["sourceFiles"] = len(_collect())
    docs = kb.list_docs()
    data["publishedCount"] = sum(1 for d in docs if d["status"] == "published" and d["enabled"])
    data["draftCount"] = sum(1 for d in docs if d["status"] != "published")
    data["categories"] = list(CATEGORIES)
    return data


@router.get("/search")
def search(q: str = Query(..., min_length=1), topK: int = Query(4, ge=1, le=20)) -> dict[str, Any]:
    rt = current()
    hits = kb.search(q, top_k=topK, min_score=rt.number("rag_min_score", 0.18))
    return {"query": q, "count": len(hits), "items": hits}


# --------------------------------------------------------------------------- #
# 文档 CRUD
# --------------------------------------------------------------------------- #
@router.get("/docs")
def docs() -> list[dict[str, Any]]:
    return kb.list_docs()


@router.get("/docs/{doc_id}")
def doc_detail(doc_id: int) -> dict[str, Any]:
    doc = kb.get_doc(doc_id)
    if not doc:
        return {"ok": False, "message": f"文档 {doc_id} 不存在"}
    return {"ok": True, "doc": doc}


@router.post("/docs")
def doc_create(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    try:
        return kb.save_doc(payload)
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"保存失败：{exc}"}


@router.put("/docs/{doc_id}")
def doc_update(doc_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    try:
        return kb.update_doc(doc_id, payload)
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"保存失败：{exc}"}


@router.delete("/docs/{doc_id}")
def doc_delete(doc_id: int) -> dict[str, Any]:
    try:
        return kb.delete_doc(doc_id)
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"删除失败：{exc}"}


@router.post("/docs/{doc_id}/status")
def doc_status(doc_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    try:
        return kb.set_doc_status(doc_id, str(payload.get("status") or ""))
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"操作失败：{exc}"}


@router.post("/docs/{doc_id}/reindex")
def doc_reindex(doc_id: int) -> dict[str, Any]:
    try:
        return kb.reindex_doc(doc_id)
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"重建失败：{exc}"}


@router.get("/docs/{doc_id}/chunks")
def doc_chunks(doc_id: int) -> dict[str, Any]:
    items = kb.doc_chunks(doc_id)
    return {"docId": doc_id, "count": len(items), "items": items}


# --------------------------------------------------------------------------- #
# 上传（正文抽取后走同一条入库链路）
# --------------------------------------------------------------------------- #
def _extract(filename: str, raw: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith((".md", ".markdown", ".txt", ".csv", ".log", ".json")):
        for enc in ("utf-8", "utf-8-sig", "gbk"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="ignore")
    if name.endswith(".pdf"):
        try:
            import io

            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(raw))
            return "\n\n".join((p.extract_text() or "") for p in reader.pages)
        except ImportError as exc:
            raise ValueError("未安装 pypdf，暂不支持 PDF（pip install pypdf）") from exc
    if name.endswith(".docx"):
        try:
            import io

            from docx import Document  # type: ignore

            doc = Document(io.BytesIO(raw))
            return "\n".join(p.text for p in doc.paragraphs)
        except ImportError as exc:
            raise ValueError("未安装 python-docx，暂不支持 DOCX（pip install python-docx）") from exc
    raise ValueError("仅支持 .md / .txt / .csv / .json，以及装了依赖后的 .pdf / .docx")


@router.post("/upload")
async def upload(
    file: UploadFile = File(...),
    category: str = Query("sop"),
    publishNow: bool = Query(True),
) -> dict[str, Any]:
    raw = await file.read()
    if not raw:
        return {"ok": False, "message": "文件为空"}
    if len(raw) > 8 * 1024 * 1024:
        return {"ok": False, "message": "文件超过 8MB"}
    try:
        text = _extract(file.filename or "", raw)
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    if not text.strip():
        return {"ok": False, "message": "没抽到文字内容（可能是扫描件/图片型 PDF）"}
    stem = Path(file.filename or f"upload-{int(time.time())}").stem
    return kb.save_doc(
        {
            "docCode": f"up-{stem}"[:64],
            "title": stem,
            "category": category,
            "content": text,
            "sourceType": "upload",
            "sourcePath": None,
            "publishNow": publishNow,
        }
    )


# --------------------------------------------------------------------------- #
# 全量重建（保留原能力：把 docs/*.md 一次性同步进库）
# --------------------------------------------------------------------------- #
@router.post("/rebuild")
def rebuild() -> dict[str, Any]:
    paths = _collect()
    if not paths:
        return {"ok": False, "message": "没找到可导入的文档（docs/*.md 或 README.md）"}
    started = time.perf_counter()
    result = kb.rebuild_from_paths(paths)
    result["ok"] = True
    result["durationMs"] = int((time.perf_counter() - started) * 1000)
    result["files"] = [{"docCode": c, "path": p} for c, p in paths]
    return result
