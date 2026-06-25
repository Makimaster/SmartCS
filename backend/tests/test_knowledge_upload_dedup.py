"""上传应先按来源文件删除旧版本再入库，保证幂等（修复 #4）。"""
import io
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.api import knowledge as knowledge_api
from app.services.knowledge import chunker


def test_upload_deletes_old_before_insert(monkeypatch):
    calls: list[tuple] = []
    upload_dir = Path(__file__).parent / "_tmp_uploads"
    shutil.rmtree(upload_dir, ignore_errors=True)
    monkeypatch.setattr(knowledge_api.settings, "UPLOAD_DIR", str(upload_dir))

    def fake_process(path, **kwargs):
        return [chunker.Chunk(
            content="问题: A\n答案: B",
            metadata={"chunk_type": "faq", "source_file": "faq.md",
                      "question": "A", "answer": "B", "chunk_index": 0},
        )]

    monkeypatch.setattr(knowledge_api.chunker, "process_document", fake_process)

    async def fake_infer(texts):
        return ["售后"] * len(texts)

    monkeypatch.setattr(knowledge_api, "_infer_categories", fake_infer)

    async def fake_embed_texts(texts):
        return [{"dense": [0.1, 0.2], "sparse": {}} for _ in texts]

    async def fake_embed_sparse(texts):
        return [{} for _ in texts]

    monkeypatch.setattr(knowledge_api.embedding, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(knowledge_api.embedding, "embed_sparse", fake_embed_sparse)

    async def fake_delete_by_source(src):
        calls.append(("delete", src))
        return 0

    async def fake_insert(records):
        calls.append(("insert", len(records)))
        return len(records)

    monkeypatch.setattr(knowledge_api.vector_store, "delete_by_source", fake_delete_by_source)
    monkeypatch.setattr(knowledge_api.vector_store, "insert", fake_insert)

    client = TestClient(app)
    resp = client.post(
        "/api/knowledge/upload",
        files={"file": ("faq.md", io.BytesIO(b"Q: A\nA: B"), "text/markdown")},
    )

    assert resp.status_code == 200
    # delete_by_source 必须在 insert 之前调用，且针对正确的文件名
    assert [c[0] for c in calls] == ["delete", "insert"]
    assert calls[0] == ("delete", "faq.md")
    shutil.rmtree(upload_dir, ignore_errors=True)


def test_stats_degrades_when_vector_store_unavailable(monkeypatch):
    async def fake_stats():
        raise RuntimeError("milvus unavailable")

    monkeypatch.setattr(knowledge_api.vector_store, "stats", fake_stats)

    client = TestClient(app)
    resp = client.get("/api/knowledge/stats")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["total"] == 0
    assert "milvus unavailable" in body["data"]["error"]


def test_create_update_list_faq(monkeypatch):
    records: dict[str, dict] = {}

    async def fake_embed_texts(texts):
        return [{"dense": [0.1, 0.2]} for _ in texts]

    async def fake_embed_sparse(texts):
        return [{} for _ in texts]

    async def fake_insert(items):
        for item in items:
            records[item["id"]] = item
        return len(items)

    async def fake_list(limit=20, offset=0, category=None):
        values = list(records.values())
        if category:
            values = [item for item in values if item["category"] == category]
        return {"items": values[offset:offset + limit], "total": len(values), "page": 1, "size": limit}

    async def fake_get(doc_id):
        return records.get(doc_id)

    async def fake_delete(doc_id):
        records.pop(doc_id, None)
        return True

    monkeypatch.setattr(knowledge_api.embedding, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(knowledge_api.embedding, "embed_sparse", fake_embed_sparse)
    monkeypatch.setattr(knowledge_api.vector_store, "insert", fake_insert)
    monkeypatch.setattr(knowledge_api.vector_store, "list_items", fake_list)
    monkeypatch.setattr(knowledge_api.vector_store, "get", fake_get)
    monkeypatch.setattr(knowledge_api.vector_store, "delete", fake_delete)

    client = TestClient(app)
    create_resp = client.post(
        "/api/knowledge",
        json={"question": "如何退货？", "answer": "7天无理由退货", "category": "售后"},
    )
    assert create_resp.status_code == 200
    doc_id = create_resp.json()["data"]["id"]

    update_resp = client.put(
        f"/api/knowledge/{doc_id}",
        json={"question": "退货规则？", "answer": "签收7天内可退", "category": "售后"},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["data"]["question"] == "退货规则？"

    list_resp = client.get("/api/knowledge", params={"category": "售后"})
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 1


def test_batch_delete_knowledge_items(monkeypatch):
    existing = {"a", "b"}
    calls: list[str] = []

    async def fake_get(doc_id):
        return {"id": doc_id} if doc_id in existing else None

    async def fake_delete(doc_id):
        calls.append(doc_id)
        return True

    monkeypatch.setattr(knowledge_api.vector_store, "get", fake_get)
    monkeypatch.setattr(knowledge_api.vector_store, "delete", fake_delete)

    client = TestClient(app)
    resp = client.post("/api/knowledge/batch-delete", json={"ids": ["a", "b", "missing"]})

    assert resp.status_code == 200
    body = resp.json()["data"]
    assert calls == ["a", "b"]
    assert body["deleted_count"] == 2
    assert body["failed_ids"] == ["missing"]
