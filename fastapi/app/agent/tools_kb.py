"""知识库检索工具：给「知识库专家」用，也为 RAG 提供统一入口。

回答"入库单怎么审核""冻结怎么解冻""安全库存怎么定"这类**制度/流程**问题，
必须靠检索到的原文，不能靠模型记忆。
"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import tool

from app.core.db import dumps
from app.core.runtime_config import current
from app.rag import store as kb


def _top_k(value: int | None) -> int:
    rt = current()
    default = int(rt.number("rag_top_k", 4)) if rt else 4
    try:
        n = int(value if value is not None else default)
    except (TypeError, ValueError):
        n = default
    return max(1, min(10, n))


@tool
def search_knowledge_base(query: str, top_k: int | None = None) -> str:
    """在仓储知识库（SOP / 操作规范 / 接口契约 / 常见问题）里做向量检索，返回最相关的原文片段。

    什么时候用：用户问**流程、制度、规范、怎么操作、步骤、口径定义、字段含义**时。
    什么时候不用：问具体数字（库存多少、哪些单待审）→ 交给对应的数据专家。

    参数：
    - query: 用户原问题或关键词，中文即可。
    - top_k: 返回片段数，留空用管理员的全局设置（默认 4）。
    """
    rt = current()
    if rt and not rt.flag("rag_enabled", True):
        return dumps({"kind": "kb_search", "enabled": False, "count": 0, "items": [],
                      "message": "知识库检索已被管理员关闭"})

    min_score = rt.number("rag_min_score", 0.18) if rt else 0.18
    hits = kb.search(query, top_k=_top_k(top_k), min_score=min_score)
    items: list[dict[str, Any]] = [
        {
            "score": h["score"],
            "docCode": h["docCode"],
            "docTitle": h["docTitle"],
            "category": h["category"],
            "chunkNo": h["chunkNo"],
            "content": h["content"][:900],
        }
        for h in hits
    ]
    payload: dict[str, Any] = {
        "kind": "kb_search",
        "enabled": True,
        "query": query,
        "count": len(items),
        "items": items,
    }
    if not items:
        payload["message"] = "知识库里没有够相关的内容（可让管理员在「AI 设置 → 知识库」重建索引或补充文档）"
    return json.dumps(payload, ensure_ascii=False, default=str)


KB_TOOLS = [search_knowledge_base]
KB_TOOL_MAP = {t.name: t for t in KB_TOOLS}
