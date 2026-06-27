"""入库前字节安全截断，防 VARCHAR 溢出（修复 #2）。"""
from app.services.knowledge import vector_store


def test_truncate_ascii_cuts_to_limit():
    assert vector_store._truncate_to_bytes("hello", 3) == "hel"


def test_truncate_returns_original_when_within_limit():
    assert vector_store._truncate_to_bytes("hi", 10) == "hi"


def test_truncate_does_not_break_multibyte_char():
    # 每个汉字 UTF-8 占 3 字节；限 7 字节只能放下 2 个完整汉字（6 字节），
    # 第 3 个汉字被部分截断的字节应被丢弃，而不是产生乱码。
    out = vector_store._truncate_to_bytes("退货政策", 7)
    assert out == "退货"
    assert len(out.encode("utf-8")) <= 7
