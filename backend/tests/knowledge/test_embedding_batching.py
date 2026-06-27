from types import SimpleNamespace

import pytest

from app.services.knowledge import embedding


class FakeEmbeddingClient:
    def __init__(self):
        self.batch_sizes = []
        self.embeddings = SimpleNamespace(create=self.create)

    async def create(self, *, model, input, dimensions, encoding_format):
        self.batch_sizes.append(len(input))
        if len(input) > 10:
            raise AssertionError("provider batch limit exceeded")
        data = [
            SimpleNamespace(embedding=[float(index)] * dimensions)
            for index, _ in enumerate(input)
        ]
        return SimpleNamespace(data=data)


@pytest.mark.asyncio
async def test_embed_texts_caps_dashscope_batches_at_provider_limit(monkeypatch):
    client = FakeEmbeddingClient()
    monkeypatch.setattr(embedding.settings, "EMBEDDING_BATCH_SIZE", 32)
    monkeypatch.setattr(embedding.settings, "EMBEDDING_MAX_CONCURRENCY", 4)
    monkeypatch.setattr(embedding.settings, "EMBEDDING_DIM", 3)
    monkeypatch.setattr(embedding, "_get_api_key", lambda: "test-key")
    monkeypatch.setattr(embedding, "_get_client", lambda: client)

    results = await embedding.embed_texts([f"text-{index}" for index in range(25)])

    assert client.batch_sizes == [10, 10, 5]
    assert len(results) == 25
    assert results[0]["dense"] == [0.0, 0.0, 0.0]
