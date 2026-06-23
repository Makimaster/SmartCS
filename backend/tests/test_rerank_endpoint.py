from app.services.knowledge import retriever


def test_dashscope_rerank_endpoint_uses_text_rerank_service():
    assert retriever.RERANK_ENDPOINT.endswith(
        "/api/v1/services/rerank/text-rerank/text-rerank"
    )
