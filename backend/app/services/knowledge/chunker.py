"""文档解析与智能切分（模块 1.1）。

要点：
- 支持 .md / .txt / .json / .csv
- 按 FAQ 的 Q&A 对拆分，保留完整问答对
- 长文档按语义段落切分，重叠 15-20%
- 表格整体保留不切分
"""
from dataclasses import dataclass


@dataclass
class Chunk:
    content: str
    metadata: dict


def load_document(path: str) -> str:
    """加载文档原始文本。TODO(模块1)。"""
    raise NotImplementedError


def split_text(text: str, overlap: float = 0.18) -> list[Chunk]:
    """智能切分为 Chunk 列表。TODO(模块1)。"""
    raise NotImplementedError


def clean_text(text: str) -> str:
    """文本清洗：去 HTML 标签、统一标点、过滤无意义内容。TODO(模块1)。"""
    raise NotImplementedError
