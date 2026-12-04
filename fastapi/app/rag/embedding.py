"""轻量向量化：不依赖 numpy / 外部 embedding 服务，纯 Python 实现。

设计取舍（为什么不用 sentence-transformers / chromadb）：
- 本机没有 numpy/faiss，装 torch 要 2GB+，对一个演示级 WMS 不划算；
- 业务问答是**领域短文本**（SOP、库位编码、单据号），字符 n-gram + hashing + IDF
  这类词法向量在中英混排的仓储语料上召回率足够，且完全离线、可解释；
- 预留 `provider=openai` 分支：管理员在「AI 设置」里配了支持 `/embeddings` 的网关时，
  改用真实语义向量，接口保持同一份签名。

向量形式：512 维稀疏 hashing（带符号），L2 归一化后存 JSON 数组，
检索时余弦相似度 = 点积（因为都归一化过）。
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Iterable

DIM = 512
NGRAM_MIN = 2  # 中文单字区分度太低，只取 2~3 字 n-gram
NGRAM_MAX = 3

# 只保留中英数，其余作为分隔符（标点/空白不进向量，避免噪声）
_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]+")


def _sign(feature: str) -> float:
    """用第二个哈希决定符号，抵消 hashing 碰撞带来的系统性偏移。"""
    h = hashlib.md5(("s:" + feature).encode("utf-8")).hexdigest()
    return 1.0 if int(h[:8], 16) % 2 == 0 else -1.0


def _bucket(feature: str) -> int:
    h = hashlib.md5(feature.encode("utf-8")).hexdigest()
    return int(h[8:16], 16) % DIM


def features(text: str) -> list[str]:
    """切特征：中文按 1~3 字符 n-gram，英文/数字按整词 + 前缀。"""
    out: list[str] = []
    for m in _TOKEN_RE.finditer((text or "").lower()):
        tok = m.group(0)
        if tok[0] in "0123456789" or tok.isascii():
            out.append(tok)
            if len(tok) > 3:  # A-01-01 / RK202611190003 这类编码再切一刀
                out.append(tok[:3])
            continue
        n = len(tok)
        for size in range(NGRAM_MIN, NGRAM_MAX + 1):
            if n < size:
                continue
            for i in range(n - size + 1):
                out.append(tok[i : i + size])
    return out


def term_freq(text: str) -> dict[str, float]:
    tf: dict[str, float] = {}
    for f in features(text):
        tf[f] = tf.get(f, 0.0) + 1.0
    return tf


def build_idf(corpus: Iterable[str]) -> dict[str, float]:
    """语料级 IDF：log((N+1)/(df+1)) + 1，重建索引时算一次并落盘。"""
    docs = [term_freq(t) for t in corpus]
    n = len(docs) or 1
    df: dict[str, int] = {}
    for tf in docs:
        for term in tf:
            df[term] = df.get(term, 0) + 1
    return {term: math.log((n + 1) / (d + 1)) + 1.0 for term, d in df.items()}


def embed(text: str, idf: dict[str, float] | None = None) -> tuple[list[float], float]:
    """返回 (归一化向量, L2 范数)。范数一并存库，检索时可跳过开方。"""
    vec = [0.0] * DIM
    tf = term_freq(text)
    if not tf:
        return vec, 0.0
    for term, freq in tf.items():
        w = (1.0 + math.log(freq)) * (idf.get(term, 1.0) if idf else 1.0)
        idx = _bucket(term)
        vec[idx] += _sign(term) * w
    norm = math.sqrt(sum(v * v for v in vec)) or 0.0
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec, round(norm, 6)


def cosine(a: list[float], b: list[float]) -> float:
    """两边都已归一化 → 点积即余弦；长度不一致时按短的算（防御脏数据）。"""
    n = min(len(a), len(b))
    return sum(a[i] * b[i] for i in range(n))


def to_json(vec: list[float]) -> str:
    return json.dumps(vec, separators=(",", ":"))


def from_json(raw: str) -> list[float]:
    try:
        v = json.loads(raw or "[]")
        return [float(x) for x in v]
    except Exception:  # noqa: BLE001 - 脏数据按空向量处理
        return []


def stats() -> dict[str, Any]:
    return {"dim": "sparse", "ngram": [NGRAM_MIN, NGRAM_MAX], "provider": "local-sparse-idf"}

# --------------------------------------------------------------------------- #
# 稀疏向量（当前默认）：词项 -> 权重，零哈希碰撞，纯 Python 也很快
# --------------------------------------------------------------------------- #
def to_sparse(text: str, idf: dict[str, float] | None = None) -> tuple[dict[str, float], float]:
    """返回 (L2 归一化的稀疏向量, L2 范数)。空文本返回 ({}, 0.0)。"""
    tf = term_freq(text)
    if not tf:
        return {}, 0.0
    vec: dict[str, float] = {}
    for term, freq in tf.items():
        w = (1.0 + math.log(freq)) * (idf.get(term, 1.0) if idf else 1.0)
        vec[term] = w
    norm = math.sqrt(sum(w * w for w in vec.values())) or 0.0
    if norm > 0:
        vec = {k: round(v / norm, 6) for k, v in vec.items()}
    return vec, round(norm, 6)


def sparse_cosine(a: dict[str, float], b: dict[str, float]) -> float:
    """稀疏余弦：只遍历较短的一侧，O(min(|a|,|b|))。两边都已归一化 → 点积。"""
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    return sum(w * b.get(t, 0.0) for t, w in a.items())


def sparse_to_json(vec: dict[str, float]) -> str:
    return json.dumps(vec, ensure_ascii=False, separators=(",", ":"))


def sparse_from_json(raw: str) -> dict[str, float]:
    try:
        data = json.loads(raw or "{}")
        if isinstance(data, dict):
            return {str(k): float(v) for k, v in data.items()}
        return {}
    except Exception:  # noqa: BLE001
        return {}