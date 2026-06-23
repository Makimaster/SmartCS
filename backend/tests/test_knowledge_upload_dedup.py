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
