"""把 FAQ 文档上传到 Milvus 知识库。

前提：后端已启动（uvicorn app.main:app --port 8000）
"""
import requests
from pathlib import Path

FAQ_DIR = Path(__file__).parent / "faq"
API = "http://localhost:8000/api/knowledge/upload"

for md_file in sorted(FAQ_DIR.glob("*.md")):
    print(f"上传: {md_file.name} ...", end=" ")
    with open(md_file, "rb") as f:
        resp = requests.post(API, files={"file": (md_file.name, f, "text/markdown")})
    print(resp.json()["message"] if resp.ok else resp.text)
    if not resp.ok:
        print(f"  ⚠️ 响应: {resp.text[:200]}")

# 查看统计
resp = requests.get("http://localhost:8000/api/knowledge/stats")
print(f"\n知识库统计: {resp.json()}")
