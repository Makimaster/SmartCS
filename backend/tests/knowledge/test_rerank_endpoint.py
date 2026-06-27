from app.services.knowledge import retriever


def test_dashscope_rerank_endpoint_uses_text_rerank_service():
    assert retriever.RERANK_ENDPOINT.endswith(
        "/api/v1/services/rerank/text-rerank/text-rerank"
    )


def test_get_rerank_api_key_falls_back_to_dashscope_env(monkeypatch):
    monkeypatch.setattr(retriever.settings, "RERANK_API_KEY", "")
    monkeypatch.setattr(retriever.settings, "EMBEDDING_API_KEY", "")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "dashscope-key")

    assert retriever._get_rerank_api_key() == "dashscope-key"
