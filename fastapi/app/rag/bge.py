"""真 embedding：BAAI/bge-small-zh-v1.5（512 维，中文检索，CPU 足够快）。

- 模型按需加载一次并常驻（首次约 2–4s，之后单条编码 ~5ms）；
- bge 系列检索时**查询侧**加指令前缀效果更好，文档侧不加；
- 模型目录优先取 `WMS_EMBEDDING_MODEL`（可给本地路径），否则用 HF 上的 id；
- 下载走 `HF_ENDPOINT`（默认 https://hf-mirror.com，国内直连可用）。
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

MODEL_NAME = os.getenv("WMS_EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5")
QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："

_lock = threading.Lock()
_model: Any = None
_dim: int | None = None
_load_ms: int | None = None


def available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def get_model() -> Any:
    global _model, _dim, _load_ms
    with _lock:
        if _model is None:
            from sentence_transformers import SentenceTransformer

            started = time.perf_counter()
            _model = SentenceTransformer(MODEL_NAME, device="cpu")
            # sentence-transformers 6.x 改了方法名，两者都兼容一下
            getter = getattr(_model, "get_embedding_dimension", None) or _model.get_sentence_embedding_dimension
            _dim = int(getter())
            _load_ms = int((time.perf_counter() - started) * 1000)
        return _model


def dim() -> int:
    get_model()
    return int(_dim or 512)


def encode_documents(texts: list[str]) -> list[list[float]]:
    model = get_model()
    vecs = model.encode(texts, normalize_embeddings=True, batch_size=16, show_progress_bar=False)
    return [[float(x) for x in v] for v in vecs]


def encode_query(text: str) -> list[float]:
    model = get_model()
    vec = model.encode([QUERY_PREFIX + (text or "")], normalize_embeddings=True, show_progress_bar=False)[0]
    return [float(x) for x in vec]


def info() -> dict[str, Any]:
    return {
        "model": MODEL_NAME,
        # 模型还没加载时也要报出已知维度（bge-small-zh 系列固定 512），避免页面上显示 0 维
        "dim": _dim or 512,
        "loaded": _model is not None,
        "loadMs": _load_ms,
        "device": "cpu",
    }
