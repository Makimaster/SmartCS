"""文档解析与智能切分（模块 1.1）。

要点：
- 支持 .md / .txt / .json / .csv
- 按 FAQ 的 Q&A 对拆分，保留完整问答对
- 长文档按语义段落切分，重叠 15-20%
- 表格整体保留不切分
"""
import csv
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class Chunk:
    """切分后的文本块。"""

    content: str
    metadata: dict = field(default_factory=dict)

    # metadata 约定字段：
    #   chunk_type:      "faq" | "paragraph" | "table"
    #   source_file:      原始文件名
    #   category:         产品 / 物流 / 售后 / 支付（可选）
    #   question:         FAQ 原始问题（仅 faq 类型）
    #   answer:           FAQ 原始答案（仅 faq 类型）
    #   chunk_index:      在原文中的序号
    #   overlap_with_prev: 是否与前一个 chunk 有重叠


# ---------------------------------------------------------------------------
# JSON / CSV 中常见的 Q&A key 名映射
# ---------------------------------------------------------------------------

_QUESTION_KEYS = {"question", "q", "问题", "title", "标题"}
_ANSWER_KEYS = {"answer", "a", "答案", "content", "内容", "reply", "回复"}


def _find_key(row: dict, candidates: set[str]) -> str | None:
    """在 dict 的 key 中查找匹配的候选键名（忽略大小写、去空格）。"""
    normalized = {k.strip().lower(): k for k in row}
    for c in candidates:
        if c in normalized:
            return normalized[c]
    return None


# ---------------------------------------------------------------------------
# 文档加载器
# ---------------------------------------------------------------------------

def load_document(path: str) -> tuple[str, str, dict]:
    """加载文档原始文本。

    Returns:
        (raw_text, file_format, extra_metadata)
        - file_format: "txt" | "md" | "json" | "csv"
        - extra_metadata: json/csv 解析出的结构化 Q&A 对列表等
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"文件不存在: {path}")

    suffix = p.suffix.lower().lstrip(".")
    if suffix not in {"txt", "md", "json", "csv"}:
        raise ValueError(f"不支持的文件格式: .{suffix}")

    raw_text = p.read_text(encoding="utf-8")
    extra: dict = {"source_file": p.name}

    if suffix == "json":
        faq_pairs = _parse_json_faq(raw_text)
        if faq_pairs:
            extra["faq_pairs"] = faq_pairs
    elif suffix == "csv":
        faq_pairs = _parse_csv_faq(raw_text)
        if faq_pairs:
            extra["faq_pairs"] = faq_pairs

    return raw_text, suffix, extra


def _parse_json_faq(raw: str) -> list[dict[str, str]] | None:
    """从 JSON 中提取 Q&A 对，兼容数组与嵌套结构。"""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None

    # 统一为 list
    if isinstance(data, dict):
        # 尝试取第一个 list 类型的值
        for v in data.values():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                data = v
                break
        else:
            return None

    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return None

    # 探测 key 名
    q_key = _find_key(data[0], _QUESTION_KEYS)
    a_key = _find_key(data[0], _ANSWER_KEYS)
    if not q_key or not a_key:
        return None

    pairs = []
    for item in data:
        if q_key in item and a_key in item:
            pairs.append({"question": str(item[q_key]).strip(),
                          "answer": str(item[a_key]).strip()})
    return pairs or None


def _parse_csv_faq(raw: str) -> list[dict[str, str]] | None:
    """从 CSV 中提取 Q&A 对。"""
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames:
        return None

    q_key = _find_key({f: f for f in reader.fieldnames}, _QUESTION_KEYS)
    a_key = _find_key({f: f for f in reader.fieldnames}, _ANSWER_KEYS)
    if not q_key or not a_key:
        return None

    pairs = []
    for row in reader:
        q = row.get(q_key, "").strip()
        a = row.get(a_key, "").strip()
        if q and a:
            pairs.append({"question": q, "answer": a})
    return pairs or None


# ---------------------------------------------------------------------------
# 文本清洗管线
# ---------------------------------------------------------------------------

# 噪音关键词
_NOISE_PATTERNS = [
    r"点击查看更多",
    r"扫码关注.*",
    r"关注公众号.*",
    r"长按识别.*",
    r"点击阅读原文",
    r"分享到.*",
    r"版权所有.*",
    r"Copyright ©.*",
]

# 全角→半角 标点映射（只映射易混的常用符号）
_PUNCT_MAP = str.maketrans(
    {
        "，": ",",
        "。": ".",
        "！": "!",
        "？": "?",
        "：": ":",
        "；": ";",
        "（": "(",
        "）": ")",
        "【": "[",
        "】": "]",
        "\"": '"',
        "'": "'",
    }
)

# HTML 标签正则（排除 table 相关，表格单独保护）
_HTML_TAG_RE = re.compile(r"<(?!/?(?:table|thead|tbody|tr|th|td)\b)[^>]+>", re.IGNORECASE)

# Markdown 表格行
_MD_TABLE_ROW_RE = re.compile(r"^\|(.+)\|$")

# HTML 表格块
_HTML_TABLE_RE = re.compile(r"<table[\s\S]*?</table>", re.IGNORECASE)


def clean_text(text: str) -> str:
    """文本清洗：去 HTML 标签、统一标点、过滤无意义内容。

    表格内容（Markdown / HTML）会被保护，不误删。
    """
    # 1) 提取并保护表格区域 → 占位符
    tables: list[str] = []

    def _save_html_table(m: re.Match) -> str:
        tables.append(m.group(0))
        return f"\n{{{{TABLE_{len(tables) - 1}}}}}\n"

    text = _HTML_TABLE_RE.sub(_save_html_table, text)

    # 保护 Markdown 表格（连续 >=2 行的 |...| 行）
    text = _protect_md_tables(text, tables)

    # 2) 清除 HTML 标签（已排除 table 相关标签）
    text = _HTML_TAG_RE.sub("", text)

    # 3) 去除 HTML 实体
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&[a-zA-Z]+;", "", text)

    # 4) 标点统一（全角→半角）
    text = text.translate(_PUNCT_MAP)

    # 5) 空白符规范化
    text = re.sub(r"[ \t]+", " ", text)          # 多空格→单空格
    text = re.sub(r"\n{3,}", "\n\n", text)        # 多换行→双换行
    text = text.strip()

    # 6) 噪音过滤
    for pattern in _NOISE_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    # 7) 还原表格
    for i, tbl in enumerate(tables):
        text = text.replace(f"{{{{TABLE_{i}}}}}", tbl)

    return text.strip()


def _protect_md_tables(text: str, tables: list[str]) -> str:
    """将 Markdown 表格区域替换为占位符。"""
    lines = text.split("\n")
    result: list[str] = []
    table_buf: list[str] = []
    in_table = False

    for line in lines:
        stripped = line.strip()
        if _MD_TABLE_ROW_RE.match(stripped) or stripped.startswith("|") and stripped.endswith("|"):
            table_buf.append(line)
            in_table = True
        elif in_table and stripped.startswith("|-"):
            # 分隔行
            table_buf.append(line)
        else:
            if in_table and len(table_buf) >= 2:
                tbl_text = "\n".join(table_buf)
                tables.append(tbl_text)
                result.append(f"{{{{TABLE_{len(tables) - 1}}}}}")
            elif in_table:
                result.extend(table_buf)
            table_buf = []
            in_table = False
            result.append(line)

    # 尾部表格
    if in_table and len(table_buf) >= 2:
        tbl_text = "\n".join(table_buf)
        tables.append(tbl_text)
        result.append(f"{{{{TABLE_{len(tables) - 1}}}}}")
    elif in_table:
        result.extend(table_buf)

    return "\n".join(result)


# ---------------------------------------------------------------------------
# 智能文本切分器
# ---------------------------------------------------------------------------

# FAQ 模式正则
_FAQ_Q_RE = re.compile(
    r"^(?:#{1,3}\s*)?(?:Q[:：]|问[:：]|问题[:：])\s*", re.IGNORECASE | re.MULTILINE
)
_FAQ_A_RE = re.compile(
    r"^(?:#{1,3}\s*)?(?:A[:：]|答[:：]|答案[:：]|回答[:：])\s*", re.IGNORECASE | re.MULTILINE
)

# 中文句子分隔符
_SENTENCE_END_RE = re.compile(r"(?<=[。！？；\n])")

# 默认参数
_DEFAULT_MAX_CHUNK_SIZE = 500
_DEFAULT_OVERLAP_RATIO = 0.18


def split_text(
    text: str,
    overlap: float = _DEFAULT_OVERLAP_RATIO,
    max_chunk_size: int = _DEFAULT_MAX_CHUNK_SIZE,
    source_file: str = "",
) -> list[Chunk]:
    """智能切分为 Chunk 列表。

    策略自动切换：
    - 结构化 Q&A → 逐对拆分
    - 表格 → 整体保留
    - 普通长文档 → 语义段落切分 + 重叠
    """
    chunks: list[Chunk] = []
    idx = 0

    # ---- 策略 A: FAQ Q&A 对拆分 ----
    faq_chunks = _split_faq(text, source_file)
    if faq_chunks:
        for c in faq_chunks:
            c.metadata["chunk_index"] = idx
            chunks.append(c)
            idx += 1
        return chunks

    # ---- 混合策略: 先提取表格（策略 C），再对剩余文本段落切分（策略 B）----
    table_chunks, remaining = _extract_tables(text, source_file)

    # 表格 chunk 需要和段落 chunk 按出现顺序排列，这里简化处理：
    # 先收集表格 chunk，再对剩余文本做段落切分，最后统一编号
    for c in table_chunks:
        chunks.append(c)

    if remaining.strip():
        para_chunks = _split_paragraphs(remaining, overlap, max_chunk_size, source_file)
        chunks.extend(para_chunks)

    # 重新编号
    for i, c in enumerate(chunks):
        c.metadata["chunk_index"] = i

    return chunks


def _split_faq(text: str, source_file: str) -> list[Chunk]:
    """策略 A: 按 FAQ Q&A 对拆分。"""
    # 按 Q 标记拆分
    q_positions = [m.start() for m in _FAQ_Q_RE.finditer(text)]
    if not q_positions:
        return []

    chunks: list[Chunk] = []
    for i, q_pos in enumerate(q_positions):
        # 取当前 Q 到下一个 Q 之间的文本
        end = q_positions[i + 1] if i + 1 < len(q_positions) else len(text)
        block = text[q_pos:end].strip()

        # 从 block 中分离 Q 和 A
        q_match = _FAQ_Q_RE.match(block)
        if not q_match:
            continue
        q_part = block[q_match.end():]

        a_match = _FAQ_A_RE.search(q_part)
        if a_match:
            question = q_part[: a_match.start()].strip()
            answer = q_part[a_match.end():].strip()
        else:
            question = q_part.strip()
            answer = ""

        if not question:
            continue

        content = f"问题: {question}\n答案: {answer}" if answer else f"问题: {question}"
        chunks.append(Chunk(
            content=content,
            metadata={
                "chunk_type": "faq",
                "source_file": source_file,
                "question": question,
                "answer": answer,
            },
        ))

    return chunks


def _extract_tables(text: str, source_file: str) -> tuple[list[Chunk], str]:
    """策略 C: 提取表格为整体 Chunk，返回剩余文本。"""
    chunks: list[Chunk] = []

    # HTML 表格
    def _extract_html(m: re.Match) -> str:
        chunks.append(Chunk(
            content=m.group(0),
            metadata={"chunk_type": "table", "source_file": source_file},
        ))
        return ""

    remaining = _HTML_TABLE_RE.sub(_extract_html, text)

    # Markdown 表格
    lines = remaining.split("\n")
    result_lines: list[str] = []
    table_buf: list[str] = []
    in_table = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|") and "|" in stripped[1:-1]:
            table_buf.append(line)
            in_table = True
        elif in_table and re.match(r"^\|[\s\-:|]+\|$", stripped):
            # 分隔行
            table_buf.append(line)
        else:
            if in_table and len(table_buf) >= 2:
                chunks.append(Chunk(
                    content="\n".join(table_buf),
                    metadata={"chunk_type": "table", "source_file": source_file},
                ))
            elif in_table:
                result_lines.extend(table_buf)
            table_buf = []
            in_table = False
            result_lines.append(line)

    # 尾部
    if in_table and len(table_buf) >= 2:
        chunks.append(Chunk(
            content="\n".join(table_buf),
            metadata={"chunk_type": "table", "source_file": source_file},
        ))
    elif in_table:
        result_lines.extend(table_buf)

    return chunks, "\n".join(result_lines)


def _split_paragraphs(
    text: str,
    overlap: float,
    max_chunk_size: int,
    source_file: str,
) -> list[Chunk]:
    """策略 B: 语义段落切分，重叠 15-20%。"""
    overlap_chars = int(max_chunk_size * overlap)
    chunks: list[Chunk] = []

    # 1) 按 Markdown 标题或空行分段
    sections = _split_by_heading_or_blank(text)

    # 2) 对每段检查长度，超长则按句子再切
    for section in sections:
        section = section.strip()
        if not section:
            continue

        if len(section) <= max_chunk_size:
            chunks.append(Chunk(
                content=section,
                metadata={
                    "chunk_type": "paragraph",
                    "source_file": source_file,
                    "overlap_with_prev": False,
                },
            ))
        else:
            # 按句子边界切分
            sub_chunks = _split_by_sentences(section, max_chunk_size, overlap_chars, source_file)
            chunks.extend(sub_chunks)

    return chunks


def _split_by_heading_or_blank(text: str) -> list[str]:
    """按 Markdown 标题（#）或连续空行分段。"""
    # 先按标题拆分
    parts = re.split(r"(?=\n#{1,6}\s)", text)
    # 再对每个部分按空行拆分
    sections: list[str] = []
    for part in parts:
        sub = re.split(r"\n{2,}", part.strip())
        sections.extend(s for s in sub if s.strip())
    return sections


def _split_by_sentences(
    text: str,
    max_size: int,
    overlap_chars: int,
    source_file: str,
) -> list[Chunk]:
    """按句子边界切分超长段落，带重叠。"""
    sentences = _SENTENCE_END_RE.split(text)
    sentences = [s for s in sentences if s.strip()]

    chunks: list[Chunk] = []
    current = ""
    prev_tail = ""  # 上一段尾部，作为重叠拼入下一段开头

    for sent in sentences:
        # 如果加上 prev_tail 和当前句子仍不超限
        candidate = prev_tail + sent if not current else current + sent

        if len(candidate) <= max_size:
            current = candidate
        else:
            # 当前累积已达上限，输出一个 chunk
            if current:
                chunks.append(Chunk(
                    content=current.strip(),
                    metadata={
                        "chunk_type": "paragraph",
                        "source_file": source_file,
                        "overlap_with_prev": bool(prev_tail),
                    },
                ))
                # 取尾部 overlap_chars 字符作为下一段重叠
                prev_tail = current[-overlap_chars:] if overlap_chars > 0 else ""
            else:
                # 单句超长，强制截断
                prev_tail = ""

            current = prev_tail + sent

    # 最后一段
    if current.strip():
        chunks.append(Chunk(
            content=current.strip(),
            metadata={
                "chunk_type": "paragraph",
                "source_file": source_file,
                "overlap_with_prev": bool(prev_tail),
            },
        ))

    return chunks


# ---------------------------------------------------------------------------
# 便捷入口: 从文件到 Chunk 列表的一站式调用
# ---------------------------------------------------------------------------

def process_document(path: str, overlap: float = _DEFAULT_OVERLAP_RATIO,
                     max_chunk_size: int = _DEFAULT_MAX_CHUNK_SIZE) -> list[Chunk]:
    """一站式处理: 加载 → 清洗 → 切分。

    Returns:
        list[Chunk]
    """
    raw_text, fmt, extra = load_document(path)
    source_file = extra.get("source_file", "")

    # 优先使用结构化 FAQ 对
    if "faq_pairs" in extra:
        chunks: list[Chunk] = []
        for i, pair in enumerate(extra["faq_pairs"]):
            chunks.append(Chunk(
                content=f"问题: {pair['question']}\n答案: {pair['answer']}",
                metadata={
                    "chunk_type": "faq",
                    "source_file": source_file,
                    "question": pair["question"],
                    "answer": pair["answer"],
                    "chunk_index": i,
                },
            ))
        return chunks

    # 否则走 清洗 → 切分 流水线
    cleaned = clean_text(raw_text)
    return split_text(cleaned, overlap=overlap, max_chunk_size=max_chunk_size,
                      source_file=source_file)
