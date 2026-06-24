🛒 智能电商客服 Agent — 项目规划与任务分工

**项目名称**：SmartCS（Smart Customer Service）— 基于 LLM 的智能电商客服 Agent   
**开发周期**：1 周

---

## 一、项目概述

### 1.1 项目目标

构建一个基于大语言模型（LLM）的智能电商客服 Agent，具备以下核心能力：

| 能力 | 说明 |
|------|------|
| 🤖 **FAQ 自动应答** | 基于知识库检索增强（RAG），自动回答产品咨询、退换货政策、物流等高频问题 |
| 📦 **订单全链路查询** | 用户可查询订单状态、物流轨迹、售后进度 |
| 🔄 **售后处理引导** | 引导用户完成退货/换货/退款流程，生成工单 |
| 🎯 **智能商品推荐** | 基于对话上下文和用户画像，精准推荐商品 |
| 💬 **多轮对话管理** | 记忆上下文，理解用户真实意图，追问关键信息 |
| 🚨 **情感识别与转人工** | 识别用户情绪，关键时刻无缝转接人工客服 |
| 📊 **数据看板** | 管理员视角：对话量、满意度、热点问题、知识库覆盖率 |

### 1.2 场景举例

```
用户: "我前天买的手机壳还没发货，怎么回事？"
Agent: "您好，我帮您查一下。您的手机号是？"
用户: "138xxxx1234"
Agent: "查到您的订单 #20240615001：
       📦 商品：透明防摔手机壳 ×2
       📍 状态：已揽件，等待快递取件
       🚚 预计 6月18日送达
       需要我帮您催单吗？"

用户: "有没有适合送女朋友的礼物？预算 200 左右"
Agent: [检索知识库 + 推荐引擎]
      "为您推荐以下 3 款热门礼品：
       🎁 1. 星黛露毛绒公仔 ¥159（好评率 98%）
       🎁 2. 小众香薰蜡烛礼盒 ¥188（复购率 Top 3）
       🎁 3. 定制手链刻字 ¥129（7天无理由）
       需要我详细介绍哪一款？"
```

---

## 二、系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        前端 (Vue3 + TS)                          │
│  ┌───────────┐  ┌──────────────┐  ┌───────────────────────────┐ │
│  │ 客户对话页 │  │ 管理后台     │  │  数据看板                  │ │
│  │ (SSE流式)  │  │ (知识库管理)  │  │ (对话量/满意度/热点)       │ │
│  └─────┬─────┘  └──────┬───────┘  └───────────┬───────────────┘ │
└────────┼───────────────┼──────────────────────┼─────────────────┘
         │               │                      │
┌────────┴───────────────┴──────────────────────┴─────────────────┐
│                     API Gateway (FastAPI)                         │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────┐ │
│  │意图路由  │ │对话管理  │ │知识检索  │ │业务服务  │ │推荐   │ │
│  │Intent    │ │Dialog    │ │RAG       │ │Business  │ │Rec    │ │
│  │Router    │ │Manager   │ │Engine    │ │Service   │ │Engine │ │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └──┬────┘ │
│       │            │            │            │           │       │
│       └────────────┴────────────┴────────────┴───────────┘       │
│                              │                                    │
│                    ┌─────────┴─────────┐                          │
│                    │  Agent 编排引擎    │  ← 组长核心模块          │
│                    │  (Tool Calling +   │                          │
│                    │   ReAct / CoT)     │                          │
│                    └───────────────────┘                          │
└──────────────────────────────────────────────────────────────────┘
         │               │                │
┌────────┴───────┐ ┌─────┴──────┐ ┌──────┴─────────────┐
│  Milvus        │ │ PostgreSQL │ │  Redis              │
│  (向量检索)    │ │ (业务数据)  │ │  (对话缓存/会话)    │
└────────────────┘ └────────────┘ └────────────────────┘
```

### 数据流说明

1. **用户消息** → 意图路由判断类型（FAQ / 订单 / 售后 / 推荐 / 闲聊）
2. **FAQ 类** → RAG 引擎检索知识库 → LLM 润色回复
3. **订单/售后类** → 业务服务层查询 PostgreSQL → 结构化回复
4. **推荐类** → 推荐引擎检索商品 → LLM 生成推荐话术
5. **转人工** → 情感分析触发阈值 → 推送工单给人工坐席
6. **所有对话** → 写入 Redis 会话缓存 → 定期归档到 PostgreSQL

---

## 三、技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| **前端** | Vue3 + TypeScript + Pinia + Element Plus | 客户对话页 + 管理后台 + 数据看板 |
| **后端** | FastAPI (Python 3.11+) | 高性能异步 API，原生支持 SSE |
| **LLM** | Qwen3 / DeepSeek | 可切换模型 |
| **向量数据库** | Milvus (Docker) | 存储 FAQ 文档向量，支持 dense+sparse 混合检索 |
| **业务数据库** | PostgreSQL + Redis | 订单/用户/商品数据 + 会话缓存 |
| **RAG 框架**   | LangChain                                | 文档解析、索引构建、检索管道 |
| **Embedding** | BGE-M3 / text2vec-large-chinese | 中文向量化（dense + sparse） |
| **Reranker** | BGE-Reranker-v2-m3 | 检索结果重排序 |
| **部署** | Docker Compose | 一键启动所有服务 |

## 

---

## 四、详细任务清单

---

### 📁 模块 0：项目基础设施

> **组长负责**：搭建项目骨架、Docker 编排、CI/CD 配置、统一代码规范  
> **全员参与**：环境搭建、跑通基础框架

- [ ] **0.1 项目仓库初始化**：GitHub 仓库创建、`.gitignore`、分支策略（main / dev / feature/*）
- [ ] **0.2 后端骨架搭建**：FastAPI 项目结构、路由注册、异常处理中间件、日志系统
- [ ] **0.3 前端骨架搭建**：Vue3 + Vite + TypeScript + Element Plus 初始化、路由配置、Pinia Store
- [ ] **0.4 Docker Compose 编排**：编写 `docker-compose.yml`，包含 PostgreSQL、Redis、Milvus、FastAPI、前端 Nginx
- [ ] **0.5 数据契约定义**：API 接口规范（RESTful）、数据库 Schema、前端/后端对接文档
- [ ] **0.6 开发环境配置**：`.env.example` 模板、模型 API Key、各成员环境跑通验证
- [ ] **0.7 Mock 数据脚本**：编写 `scripts/seed_data.py`，生成模拟订单、商品、FAQ 知识库数据

**产出物**：

```
smartcs/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI 入口
│   │   ├── config.py            # 配置管理
│   │   ├── api/                 # 路由层
│   │   ├── models/              # SQLAlchemy 模型
│   │   ├── schemas/             # Pydantic 数据校验
│   │   ├── services/            # 业务逻辑（各模块在此开发）
│   │   └── core/                # 中间件、依赖注入
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── views/               # 页面组件
│   │   ├── components/          # 通用组件
│   │   ├── stores/              # Pinia 状态管理
│   │   ├── api/                 # Axios 请求封装
│   │   └── router/              # 路由
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── docs/
│   ├── architecture.md
│   ├── api.md
│   └── data-contracts.md
└── scripts/
    └── seed_data.py
```

---

### 📁 模块 1：知识库构建与 RAG 检索引擎

> **核心目标**：将电商 FAQ、商品手册、退换货政策等文档向量化入库，实现高精度语义检索。

#### 1.1 文档解析与预处理

- [ ] 编写文档加载器：支持 `.md`、`.txt`、`.json`、`.csv` 格式的 FAQ 文档
- [ ] 实现智能文本切分器（`backend/app/services/knowledge/chunker.py`）
  - 按 FAQ 的 Q&A 对拆分，保留完整的问答对
  - 对于长文档按语义段落切分，重叠度 15-20%
  - 表格（如尺码表、价格表）整体保留不切分
- [ ] 编写文本清洗管线：去除 HTML 标签、统一标点、过滤无意义内容

#### 1.2 向量化与索引构建

- [ ] 编写 Embedding 服务（`backend/app/services/knowledge/embedding.py`）
  - 调用 BGE-M3 / text2vec-large-chinese 生成 dense + sparse 向量
  - 批量处理，限流防抖
- [ ] Milvus Collection 初始化（`backend/app/services/knowledge/vector_store.py`）
  - 创建 `faq_knowledge` collection，配置 HNSW 索引
  - Schema：`id`、`question`、`answer`、`category`、`dense_vector`、`sparse_vector`、`metadata`
  - 设置 Partition Key（按类目分区：产品 / 物流 / 售后 / 支付）
- [ ] 实现知识库管理 API
  - `POST /api/knowledge/upload` — 上传文档并自动入库
  - `DELETE /api/knowledge/{doc_id}` — 删除知识条目
  - `GET /api/knowledge/stats` — 知识库统计（条目数、类目分布）

#### 1.3 混合检索服务

- [ ] 实现混合检索器（`backend/app/services/knowledge/retriever.py`）
  - Dense 检索（语义相似度）
  - Sparse 检索（关键词 BM25/SPLADE）
  - RRF（Reciprocal Rank Fusion）融合两种检索结果
- [ ] 集成 Reranker（BGE-Reranker-v2-m3）对 Top-20 结果重排，返回 Top-5
- [ ] 查询优化
  - 用户问题改写（补全省略、纠正错别字）
  - 查询扩展（同义词、近义词扩展）
- [ ] 结果缓存：Redis 缓存高频问题的检索结果，TTL=1h
- [ ] 检索质量自评：对无结果或低分结果返回"抱歉，我暂时无法回答"而非幻觉

**产出物**：
```
backend/app/services/knowledge/
├── __init__.py
├── chunker.py           # 文本切分器
├── embedding.py         # Embedding 服务
├── vector_store.py      # Milvus 交互
├── retriever.py         # 混合检索 + 重排
├── query_optimizer.py   # 查询优化
└── prompts/
    ├── rewrite_query.md     # 查询改写提示词
    └── evaluate_result.md   # 检索质量评估提示词
```

---

### 📁 模块 2：意图识别与多轮对话管理

> **核心目标**：精准识别用户意图，管理多轮对话状态，确保对话连贯自然。

#### 2.1 意图识别

- [ ] 定义意图分类体系（`backend/app/services/dialog/intents.py`）
  ```
  FAQ_QUERY          — 产品咨询、政策咨询
  ORDER_STATUS       — 查订单、查物流
  AFTER_SALES        — 退货、换货、退款、投诉
  PRODUCT_RECOMMEND  — 求推荐、求对比
  CHITCHAT           — 问候、感谢、闲聊
  ESCALATE_HUMAN     — 要求转人工
  ```
- [ ] 编写意图路由器（`intent_router.py`）
  - 使用 LLM + Few-shot Prompt 进行意图分类
  - 附带置信度分数，< 0.6 时降级为 FAQ 查询
  - 槽位填充（Slot Filling）：从用户话中提取关键信息（订单号、手机号、商品名、金额区间）
- [ ] 意图路由统计：记录各意图触发频率，形成热点报表

#### 2.2 多轮对话管理

- [ ] 设计对话状态机（`backend/app/services/dialog/state_machine.py`）
  ```
  IDLE → GREETING → INTENT_DETECTED → SLOT_FILLING → ACTION → RESPONSE → IDLE
                                   ↕
                            CLARIFICATION (追问)
  ```
- [ ] 实现会话管理（`session_manager.py`）
  - Redis 存储会话状态：`session:{session_id}` → `{history, current_state, slots, context}`
  - 会话过期策略：30 分钟无活动自动清理
  - 上下文窗口管理：保留最近 10 轮对话
- [ ] 槽位填充追问逻辑
  - 缺失必填字段时生成自然追问（如"请问您的手机号是？"）
  - 最大追问次数限制（3 轮），超出后降级为 FAQ 或建议转人工
- [ ] 对话摘要生成
  - 会话结束时自动生成摘要，存入 PostgreSQL
  - LLM 摘要格式：用户问题 → 解决情况 → 满意度预估

#### 2.3 情感识别与转人工

- [ ] 实现情感分析器（`sentiment_analyzer.py`）
  - 使用 LLM 对用户消息进行情感打分（1-5，1=极度不满，5=非常满意）
  - 检测关键词：投诉、退款、差评、欺骗、客服、态度
- [ ] 转人工触发策略
  - 连续 2 轮情感分 ≤ 2 → 自动转人工
  - 用户明确说"转人工"/"人工客服" → 立即转接
  - Agent 无法处理的复杂问题 → 3 轮无解后转人工
- [ ] 工单生成：转人工时自动生成工单（用户信息 + 对话摘要 + 情感分 + 紧急程度）

**产出物**：
```
backend/app/services/dialog/
├── __init__.py
├── intents.py               # 意图定义
├── intent_router.py         # 意图路由 + 槽位填充
├── state_machine.py         # 对话状态机
├── session_manager.py       # 会话管理
├── sentiment_analyzer.py    # 情感识别
├── escalation.py            # 转人工逻辑 + 工单生成
└── prompts/
    ├── intent_classify.md   # 意图分类提示词
    ├── slot_filling.md      # 槽位填充提示词
    ├── sentiment.md         # 情感分析提示词
    └── summary.md           # 对话摘要提示词
```

---

### 📁 模块 3：业务服务层

> **核心目标**：实现订单查询、售后处理、物流追踪等核心业务 API，对接模拟数据。

#### 3.1 数据库设计

- [ ] 设计 PostgreSQL 表结构
  ```sql
  -- 用户表
  users (id, phone, name, email, created_at)
  
  -- 商品表
  products (id, name, category, price, stock, description, image_url)
  
  -- 订单表
  orders (id, user_id, total_amount, status, created_at, updated_at)
  
  -- 订单明细
  order_items (id, order_id, product_id, quantity, unit_price)
  
  -- 物流表
  shipments (id, order_id, tracking_no, carrier, status, estimated_delivery, updated_at)
  
  -- 售后工单
  tickets (id, order_id, user_id, type[return/exchange/refund/complaint], status, description, created_at)
  ```
- [ ] SQLAlchemy ORM 模型定义
- [ ] Alembic 数据库迁移脚本

#### 3.2 业务 API

- [ ] **订单查询 API**
  - `POST /api/business/order/query` — 按手机号查询最近订单
  - `GET /api/business/order/{order_id}` — 单订单详情
  - 返回格式：订单号、商品列表、金额、状态、下单时间

- [ ] **物流追踪 API**
  - `GET /api/business/logistics/{order_id}` — 物流轨迹
  - 返回格式：快递公司、运单号、轨迹节点（时间 + 状态描述）、预计送达

- [ ] **售后处理 API**
  - `POST /api/business/ticket/create` — 创建售后工单
  - `GET /api/business/ticket/{ticket_id}` — 查询工单进度
  - `GET /api/business/ticket/policy/{type}` — 查询售后政策（退货条件、运费承担等）

- [ ] **商品查询 API**
  - `GET /api/business/products/search?keyword=xxx&category=xxx&min_price=xxx&max_price=xxx`
  - `GET /api/business/products/{product_id}` — 商品详情
  - 分页支持

#### 3.3 Mock 数据生成

- [ ] 编写种子数据脚本，生成：
  - 100 个模拟用户
  - 500 个商品（覆盖 3C、服饰、美妆、食品、家居）
  - 2000 条订单（多种状态：待付款/已付款/已发货/已完成/已取消）
  - 100 条售后工单
  - 物流轨迹模拟（5 家快递公司）
- [ ] SQL 初始化脚本：`scripts/init_db.sql`

**产出物**：
```
backend/app/services/business/
├── __init__.py
├── order_service.py        # 订单查询逻辑
├── logistics_service.py    # 物流追踪逻辑
├── ticket_service.py       # 售后工单逻辑
├── product_service.py      # 商品查询逻辑
└── models/
    ├── user.py
    ├── product.py
    ├── order.py
    ├── shipment.py
    └── ticket.py

scripts/
├── seed_data.py            # Mock 数据生成
└── init_db.sql             # 数据库初始化
```

---

### 📁 模块 4：智能推荐引擎

> **核心目标**：基于对话上下文 + 用户画像 + 商品特征，实现精准商品推荐。

#### 4.1 推荐策略设计

- [ ] 实现三层推荐策略（`backend/app/services/recommend/strategies.py`）

| 层级 | 策略 | 触发条件 | 说明 |
|------|------|----------|------|
| L1 冷启动 | 热门推荐 | 新用户 / 无上下文 | 按销量/好评 Top-N |
| L2 语义匹配 | LLM-Based | 用户描述需求 | 理解需求 → 检索商品 |
| L3 协同过滤 | 关联推荐 | 已有浏览/购买 | "买了X的人也买了Y" |

#### 4.2 核心实现

- [ ] 商品向量化
  - 将商品名称、描述、类目拼接为文本 → Embedding → 存入 Milvus `product_embeddings` collection
  - 定期更新（商品变更时增量同步）

- [ ] **L1 热门推荐**
  - 查询 PostgreSQL：`SELECT * FROM products ORDER BY sales_count DESC LIMIT 10`
  - 支持按类目过滤

- [ ] **L2 语义推荐**（`llm_recommender.py`）
  - 从对话中提取用户需求标签（性别、年龄、价位、风格、场景）
  - 标签 + 用户原始描述 → Embedding → Milvus 商品向量检索
  - LLM 润色推荐理由（个性化话术）
  - Prompt 模板：`prompts/product_recommend.md`

- [ ] **L3 协同过滤**
  - 简单版：基于订单共现矩阵（`order_items` 表），计算商品关联度
  - `GET /api/recommend/related/{product_id}` — 获取关联商品
  - 不需要复杂的矩阵分解，用 SQL 即可实现 MVP

#### 4.3 推荐 API

- [ ] `POST /api/recommend/personalized`
  - 入参：`{ conversation_history, user_id (optional) }`
  - 出参：`{ products: [...], reason: "...", strategy: "semantic|popular|collaborative" }`
- [ ] `GET /api/recommend/hot?category=xxx&limit=10`
- [ ] `GET /api/recommend/related/{product_id}?limit=5`

**产出物**：
```
backend/app/services/recommend/
├── __init__.py
├── strategies.py           # 推荐策略调度
├── hot_recommender.py      # 热门推荐
├── llm_recommender.py      # 语义推荐
├── collaborative.py        # 协同过滤
├── product_embedding.py    # 商品向量化
└── prompts/
    ├── product_recommend.md    # 推荐话术生成
    └── need_extraction.md      # 需求标签提取
```

---

### 📁 模块 5：Agent 编排引擎

> **核心目标**：将上述各模块串联为统一的 Agent，实现 Tool Calling + ReAct 推理循环，做最终集成。

#### 5.1 Agent 核心框架

- [ ] 实现 Agent 编排器（`backend/app/services/agent/orchestrator.py`）
  - 基于 ReAct（Reasoning + Acting）模式
  - 工具注册表：统一管理各模块提供的 Tool
  ```
  Tools:
  ├── search_faq(query)           → 知识库检索（模块1）
  ├── query_order(phone)          → 查订单（模块3）
  ├── track_logistics(order_id)   → 查物流（模块3）
  ├── create_ticket(type, desc)   → 创建工单（模块3）
  ├── recommend_products(context)  → 商品推荐（模块4）
  └── escalate_to_human(reason)   → 转人工（模块2）
  ```
- [ ] 实现 Tool Calling 调度器（`tool_executor.py`）
  - 解析 LLM 返回的 Tool Call → 执行对应函数 → 将结果回传给 LLM → 继续推理
  - 最大循环次数限制（5 轮），防止死循环
  - 超时控制（单次工具调用 ≤ 10s）

#### 5.2 系统 Prompt 设计

- [ ] 编写 Agent 系统 Prompt（`prompts/system_prompt.md`）
  - 角色定义：你是一个专业、友好、耐心的电商客服
  - 行为约束：不编造信息、不确定时说不知道、主动追问关键信息
  - 工具使用指南：何时用哪个工具
  - 安全边界：不泄露其他用户信息、不执行下单/付款操作
  - Few-shot 示例：典型对话场景示例

#### 5.3 SSE 流式输出

- [ ] 实现 SSE 推送（`backend/app/api/chat.py`）
  - `POST /api/chat/stream` — SSE 流式对话接口
  - 事件类型：
    ```
    event: thinking      → Agent 思考过程（可选展示）
    event: tool_call     → 正在调用工具（如"正在查询您的订单..."）
    event: token         → 逐字推送回复文本
    event: recommend     → 推荐商品卡片（结构化数据）
    event: escalate      → 转人工通知
    event: done          → 对话结束
    ```

#### 5.3 集成测试与优化

- [ ] 编写端到端测试用例
  - FAQ 场景：20 个常见问题，验证回复准确率 > 85%
  - 订单场景：10 个订单查询，验证信息完整性
  - 推荐场景：10 个推荐请求，验证相关性
  - 转人工场景：5 个触发条件测试
- [ ] 性能优化
  - 首字延迟（TTFT）目标 < 1.5s
  - 检索延迟目标 < 500ms
  - Redis 缓存命中率 > 60%
- [ ] 错误处理
  - LLM 超时 → 降级回复"系统繁忙，请稍后再试"
  - 工具调用失败 → 重试 1 次 → 降级为 FAQ 检索
  - Milvus 不可用 → 回退到关键词匹配

**产出物**：
```
backend/app/services/agent/
├── __init__.py
├── orchestrator.py         # Agent 编排器
├── tool_registry.py        # 工具注册表
├── tool_executor.py        # Tool Calling 调度
└── prompts/
    └── system_prompt.md    # Agent 系统 Prompt

backend/app/api/
└── chat.py                 # SSE 流式对话接口
```

---

### 📁 模块 6：前端界面与数据看板

> **核心目标**：构建客户对话页面、管理后台、数据看板，与后端 SSE 流式对接。

#### 6.1 客户对话页面（`Chat.vue`）

- [ ] 对话界面 UI
  - 聊天气泡（用户右侧蓝色，Agent 左侧灰色）
  - Markdown 渲染（粗体、列表、链接）
  - 商品卡片渲染（图片 + 价格 + 标签）
  - 快捷问题入口（"查订单""我要退货""最新优惠"）
- [ ] SSE 流式对接
  - `EventSource` 监听 `/api/chat/stream`
  - 逐字打字效果渲染
  - 工具调用状态展示（"正在查询您的订单..."）
  - 错误/断线重连
- [ ] 输入区
  - 文本输入 + 发送按钮
  - Enter 发送，Shift+Enter 换行
  - 发送中禁用输入

#### 6.2 管理后台

- [ ] **知识库管理页**（`KnowledgeManagement.vue`）
  - FAQ 列表展示（表格 + 搜索 + 分页）
  - 新增 / 编辑 / 删除 FAQ 条目
  - 批量导入（上传 .md / .json 文件）
  - 测试检索（输入问题，查看 Top-5 召回结果及分数）
- [ ] **工单管理页**（`TicketManagement.vue`）
  - 工单列表（状态筛选：待处理 / 处理中 / 已完成）
  - 工单详情（对话摘要 + 用户信息 + 情感分）
  - 状态流转（接单 → 处理中 → 完成）
- [ ] **配置页**（`Settings.vue`）
  - 模型参数调整（Temperature、Top-P、Max Tokens）
  - 转人工阈值配置
  - 热门推荐数量配置

#### 6.3 数据看板（`Dashboard.vue`）

- [ ] 核心指标卡片
  - 今日对话总量
  - 自动解决率（未转人工的对话比例）
  - 平均响应时间
  - 用户满意度（基于情感分析）
- [ ] 图表
  - 对话量趋势图（折线图，按小时/天）
  - 意图分布饼图（FAQ / 订单 / 售后 / 推荐 / 其他）
  - 热点问题 Top 10（柱状图）
  - 情感趋势图（满意度变化曲线）
- [ ] 图表库：ECharts / Chart.js

#### 6.4 前端工程

- [ ] API 请求层封装（`frontend/src/api/`）
  - `chat.ts` — SSE 流式对话
  - `knowledge.ts` — 知识库 CRUD
  - `business.ts` — 订单/物流/售后
  - `recommend.ts` — 推荐接口
  - `dashboard.ts` — 数据看板统计
- [ ]  状态管理
  - `chatStore` — 对话消息列表、会话状态
  - `knowledgeStore` — 知识库数据
  - `dashboardStore` — 看板数据
- [ ] 路由配置
  ```
  /                → 客户对话页
  /admin/knowledge → 知识库管理
  /admin/tickets   → 工单管理
  /admin/dashboard → 数据看板
  /admin/settings  → 系统配置
  ```

**产出物**：

```
frontend/src/
├── views/
│   ├── Chat.vue                    # 客户对话页
│   ├── admin/
│   │   ├── KnowledgeManagement.vue # 知识库管理
│   │   ├── TicketManagement.vue    # 工单管理
│   │   ├── Dashboard.vue           # 数据看板
│   │   └── Settings.vue            # 系统配置
│   └── Login.vue                   # 登录页
├── components/
│   ├── ChatBubble.vue              # 聊天气泡
│   ├── ProductCard.vue             # 商品卡片
│   ├── TypingIndicator.vue         # 打字动画
│   └── StatCard.vue                # 指标卡片
├── api/
│   ├── chat.ts
│   ├── knowledge.ts
│   ├── business.ts
│   ├── recommend.ts
│   └── dashboard.ts
├── stores/
│   ├── chat.ts
│   ├── knowledge.ts
│   └── dashboard.ts
└── router/
    └── index.ts
```

---

## 

---

> 📌 **本文档为项目初始规划，开发过程中可根据实际情况灵活调整。**
