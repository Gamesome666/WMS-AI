"""Milvus + bge-small-zh 冒烟测试：验证真向量写入与检索。

用法：.venv\\Scripts\\python.exe scripts\\smoke_milvus.py
用正式集合的实现（app.rag.milvus_store），跑完 drop，不动业务数据。
"""

from __future__ import annotations

import time

from app.rag import bge, milvus_store as mv

DOCS = [
    ("08-业务操作手册", "1. 入库单流程", "入库单必须走草稿(0)→提交(1)→审核完成(2)三步，只有审核完成时库存才增加"),
    ("08-业务操作手册", "6. 冻结与解冻", "冻结只改冻结量 frozen_qty，不动在库量 quantity；解冻是反向操作，用同页面「解冻」按钮"),
    ("08-业务操作手册", "5. 盘点", "盘点完成后系统计算差异 = 实盘 − 账面，只对差异行做库存调整并生成流水"),
    ("08-业务操作手册", "8. 安全库存", "低库存判定 SUM(在库量) < 安全库存下限；建议补货量补到上限而不是补到下限"),
    ("08-业务操作手册", "9. AI 代建草稿", "AI 只能创建 status=0、source=ai 的草稿单，人工必须复核批次号、供应商、单价"),
]

QUERIES = ["解冻怎么操作", "货不够卖了怎么办", "AI 建的单要人工看什么"]


def main() -> None:
    t0 = time.perf_counter()
    print("[milvus]", mv.ping())
    d = bge.dim()
    print(f"[embedding] {bge.info()} 首载 {(time.perf_counter() - t0) * 1000:.0f} ms")

    t1 = time.perf_counter()
    vectors = bge.encode_documents([f"{t}\n{c}" for _, t, c in DOCS])
    print(f"[embedding] 编码 {len(DOCS)} 条 {(time.perf_counter() - t1) * 1000:.0f} ms，dim={d}")

    rows = [
        {
            "chunk_id": i + 1,
            "doc_id": 8,
            "doc_code": code,
            "title": title,
            "category": "sop",
            "chunk_no": i + 1,
            "content": content,
            "vector": vec,
        }
        for i, ((code, title, content), vec) in enumerate(zip(DOCS, vectors))
    ]
    n = mv.replace_all(rows, d)
    print(f"[milvus] 写入 {n} 条，行数 {mv.count()}")

    ok = True
    for q in QUERIES:
        t2 = time.perf_counter()
        hits = mv.search(bge.encode_query(q), top_k=2)
        print(f"\n[query] {q}  ({(time.perf_counter() - t2) * 1000:.0f} ms)")
        for h in hits:
            print(f"   cosine={h['cosine']:.4f}  {h['docTitle']}  {h['content'][:38]}")
        ok = ok and bool(hits)

    mv.drop()
    print("\n[result]", "PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
