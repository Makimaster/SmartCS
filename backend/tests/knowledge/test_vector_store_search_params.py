import pytest

from app.services.knowledge import vector_store


class FakeMilvusClient:
    def __init__(self):
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return [[]]


@pytest.mark.asyncio
async def test_search_dense_uses_search_params(monkeypatch):
    client = FakeMilvusClient()
    monkeypatch.setattr(vector_store, "_get_client", lambda: client)

    await vector_store.search_dense([0.1, 0.2, 0.3], top_k=3, category="售后")

    assert "search_params" in client.calls[0]
    assert "param" not in client.calls[0]


@pytest.mark.asyncio
async def test_search_sparse_uses_search_params(monkeypatch):
    client = FakeMilvusClient()
    monkeypatch.setattr(vector_store, "_get_client", lambda: client)

    await vector_store.search_sparse({"1": 0.5}, top_k=3, category="售后")

    assert "search_params" in client.calls[0]
    assert "param" not in client.calls[0]
