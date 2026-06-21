"""缓存 key 必须随 top_k 变化（修复 #3）。"""
from app.services.knowledge import retriever


def test_cache_key_varies_by_top_k():
    assert retriever._cache_key("q", None, 5) != retriever._cache_key("q", None, 20)


def test_cache_key_stable_for_same_args():
    assert retriever._cache_key("退货", "售后", 5) == retriever._cache_key("退货", "售后", 5)


def test_cache_key_varies_by_category():
    assert retriever._cache_key("q", "售后", 5) != retriever._cache_key("q", "物流", 5)
