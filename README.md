# 🛒 SmartCS — 智能电商客服 Agent

基于 LLM 的智能电商客服系统：FAQ 问答（RAG）、订单/物流查询、售后引导、商品推荐、
多轮对话、情感识别转人工、数据看板。

> 项目规划详见 [SmartCS_项目规划.md](./SmartCS_项目规划.md)
> 模块分工详见 [docs/team-assignment.md](./docs/team-assignment.md)

## 技术栈

- **前端**：Vue3 + TypeScript + Vite + Pinia + Element Plus + ECharts
- **后端**：FastAPI (Python 3.11) + SQLAlchemy(async) + SSE
- **存储**：PostgreSQL（业务）+ Redis（会话/缓存）+ Milvus（向量）
- **LLM**：Qwen / DeepSeek（OpenAI 兼容协议）+ BGE-M3 Embedding + BGE-Reranker

## 目录结构

```
Smart_cs/
├── backend/        FastAPI 后端（app/api 路由，app/services 各模块业务）
├── frontend/       Vue3 前端（对话页 + 管理后台 + 看板）
├── scripts/        init_db.sql / seed_data.py
├── docs/           架构、API、数据契约、分工文档
└── docker-compose.yml
```

## 快速开始

### 方式一：Docker 一键启动（推荐用于部署验证）

```bash
cp backend/.env.example backend/.env   # 填入 LLM_API_KEY
docker compose up -d
# 前端 http://localhost:8080      后端 http://localhost:8000/docs
```

### 方式二：本地开发（推荐用于日常开发）

```bash
# 1. 只用 Docker 起依赖
docker compose up -d postgres redis milvus

# 2. 后端
cd backend
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt
cp .env.example .env                                      # 改 HOST 为 localhost
uvicorn app.main:app --reload --port 8000
pytest                                                    # 冒烟测试

# 3. 灌入 Mock 数据
python ../scripts/seed_data.py

# 4. 前端
cd ../frontend
npm install
npm run dev    # http://localhost:5173
```

打开 http://localhost:5173 ，发一条消息即可看到 SSE 流式回复（当前为骨架占位，
接入模块 5 后变为真实 Agent 回复）。

## 协作约定

见 [docs/team-assignment.md](./docs/team-assignment.md)。核心三条：
1. 分支 `main`/`dev`/`feature/*`；2. 改接口同步 `docs/data-contracts.md`；
3. 服务函数签名稳定，模块 5 靠它集成。
```
