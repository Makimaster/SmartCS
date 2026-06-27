# Module 4 Next Stage Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将模块 4 从“真实链路可用”推进到“推荐质量可解释、可联调、可扩展”的增强版与企业级扩展方案。

**Architecture:** 第二阶段优先补强现有推荐链路：Milvus 商品向量召回、订单共现关联推荐、过滤与排序规则。第三阶段在不阻塞版本交付的前提下，规划用户画像、召回 + 排序两阶段架构、反馈闭环与运营配置能力。

**Tech Stack:** FastAPI, SQLAlchemy AsyncSession, PostgreSQL, Milvus / PyMilvus, DashScope Embedding, Pytest.

---

## 当前基线

模块 4 当前已经具备推荐 API、真实商品表读取、商品向量重建、Milvus 商品检索、热门推荐和订单共现关联推荐的基础能力。下一阶段不再以“能否跑通”为核心，而是以“推荐质量、前端/Agent 联调体验、可运维性、可扩展性”为核心。

当前相关文件：

- `backend/app/api/recommend.py`：推荐 API 入口。
- `backend/app/schemas/recommend.py`：推荐请求与响应 Schema。
- `backend/app/services/recommend/product_embedding.py`：商品向量化与 Milvus 检索。
- `backend/app/services/recommend/llm_recommender.py`：语义需求提取与个性化推荐。
- `backend/app/services/recommend/collaborative.py`：关联推荐与订单共现。
- `backend/app/services/recommend/hot_recommender.py`：热门推荐。
- `backend/app/services/recommend/strategies.py`：推荐策略路由。
- `backend/tests/recommend/`：推荐模块测试。

## 阶段划分

### 第二阶段：增强版

- Milvus 商品向量检索
- 订单共现关联推荐
- 更多过滤与排序规则

第二阶段目标是把现有真实链路做稳、做准、做可验收。生产推荐链路不再使用 Mock 商品池兜底：Milvus 或 Embedding 服务不可用时只能降级到真实商品表关键词/类目召回；真实数据源不可用时返回空推荐并给出明确原因。

### 第三阶段：企业级扩展

- 真实用户画像
- 召回 + 排序两阶段架构
- 曝光/点击反馈闭环
- 运营可配置推荐策略

第三阶段目标是形成企业级推荐系统的演进蓝图。该阶段不建议一次性全部实现，应按展示价值和时间预算拆分推进。

---

## Task 1: Milvus 商品向量检索验收增强

**Files:**
- Modify: `backend/app/services/recommend/product_embedding.py`
- Modify: `backend/app/services/recommend/llm_recommender.py`
- Test: `backend/tests/recommend/test_product_vector_store.py`
- Test: `backend/tests/recommend/test_real_data_recommenders.py`

- [ ] **Step 1: 明确真实向量检索验收标准**

验收标准：

- `rebuild_all(db=db)` 从 PostgreSQL `products` 表读取商品。
- 每个商品生成向量文本并写入 `product_embeddings`。
- `search_products(query, category, limit)` 返回 `RecommendedProduct` 列表。
- 语义推荐优先使用 Milvus 召回；Milvus 不可用或为空时降级到真实商品表关键词/类目召回，不回退 Mock 商品池或热门推荐。
- `debug_info` 能体现召回数量、过滤数量和是否回退。

- [ ] **Step 2: 补充向量检索单测**

在 `backend/tests/recommend/test_product_vector_store.py` 中补充测试，覆盖：

```python
@pytest.mark.asyncio
async def test_search_products_returns_recommended_products(monkeypatch):
    async def fake_embed_texts(texts):
        return [[0.1, 0.2, 0.3]]

    class FakeClient:
        def has_collection(self, name):
            return True

        def load_collection(self, name):
            return None

        def search(self, **kwargs):
            return [[{
                "id": 1,
                "distance": 0.91,
                "entity": {
                    "product_id": 1,
                    "name": "香薰蜡烛礼盒",
                    "category": "礼品",
                    "price": 188.0,
                    "description": "适合送礼",
                    "image_url": "",
                    "sales_count": 100,
                },
            }]]

    monkeypatch.setattr(product_embedding.embedding, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(product_embedding, "_get_client", lambda: FakeClient())

    products = await product_embedding.search_products("送女朋友 礼物", category="礼品", limit=3)

    assert len(products) == 1
    assert products[0].product_id == 1
    assert products[0].name == "香薰蜡烛礼盒"
    assert products[0].score == 0.91
```

- [ ] **Step 3: 运行向量检索测试**

Run:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/recommend/test_product_vector_store.py -q
```

Expected: `passed`，且无 PyMilvus 第三方告警。

- [ ] **Step 4: 验证语义推荐使用向量召回**

在 `backend/tests/recommend/test_real_data_recommenders.py` 中确保已有测试覆盖：

```python
@pytest.mark.asyncio
async def test_semantic_recommender_uses_product_vector_search_when_available(monkeypatch):
    ...
```

该测试必须断言：

- `llm_recommender.recommend(..., db=db)` 调用了 `product_embedding.search_products`。
- 返回结果的 `strategy` 为 `semantic`。
- 返回商品来自向量召回，而不是 Mock 商品池。

- [ ] **Step 5: 运行推荐真实链路测试**

Run:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/recommend/test_real_data_recommenders.py -q
```

Expected: `passed`。

- [ ] **Step 6: 提交**

Run:

```powershell
git add backend/app/services/recommend/product_embedding.py backend/app/services/recommend/llm_recommender.py backend/tests/recommend/test_product_vector_store.py backend/tests/recommend/test_real_data_recommenders.py
git commit -m "test: 增强商品向量检索验收"
```

Expected: 提交只包含 Milvus 商品检索验收相关改动。

---

## Task 2: 订单共现关联推荐验收增强

**Files:**
- Modify: `backend/app/services/recommend/collaborative.py`
- Test: `backend/tests/recommend/test_real_data_recommenders.py`
- Test: `backend/tests/recommend/test_collaborative.py`

- [ ] **Step 1: 明确订单共现推荐规则**

规则：

- 当 `db` 可用时，优先使用 `order_items` 计算与目标商品同单出现的商品。
- 排序优先级为：共现次数降序，其次 `products.sales_count` 降序。
- 排除目标商品自身。
- 若共现结果为空或数据库不可用，返回空关联结果并给出明确原因，不回退 Mock 共购或热门推荐。

- [ ] **Step 2: 补充订单共现测试**

在 `backend/tests/recommend/test_real_data_recommenders.py` 中保留或补充测试：

```python
@pytest.mark.asyncio
async def test_collaborative_uses_order_item_cooccurrence_when_db_available():
    db = FakeDB(...)

    products = await collaborative.related(db=db, product_id=201, limit=2)

    assert [product.product_id for product in products] == [202, 203]
    assert "共现" in products[0].reason
```

- [ ] **Step 3: 补充无 Mock 回退测试**

在 `backend/tests/recommend/test_real_data_recommenders.py` 中确保覆盖：

```python
@pytest.mark.asyncio
async def test_related_returns_empty_when_db_unavailable():
    products = await related(db=None, product_id=101, limit=3)

    assert products == []
```

- [ ] **Step 4: 运行关联推荐测试**

Run:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/recommend/test_collaborative.py tests/recommend/test_real_data_recommenders.py -q
```

Expected: `passed`。

- [ ] **Step 5: 提交**

Run:

```powershell
git add backend/app/services/recommend/collaborative.py backend/tests/recommend/test_collaborative.py backend/tests/recommend/test_real_data_recommenders.py
git commit -m "test: 增强订单共现关联推荐验收"
```

Expected: 提交只包含关联推荐与测试改动。

---

## Task 3: 更多过滤与排序规则

**Files:**
- Modify: `backend/app/services/recommend/scoring.py`
- Modify: `backend/app/services/recommend/llm_recommender.py`
- Modify: `backend/app/schemas/recommend.py`
- Test: `backend/tests/recommend/test_scoring.py`
- Test: `backend/tests/recommend/test_semantic_recommender.py`

- [ ] **Step 1: 明确排序规则边界**

本阶段只做轻量规则排序，不引入训练模型。

排序信号：

- 预算匹配：价格落在 `budget_min` 与 `budget_max` 内加分。
- 类目匹配：商品类目匹配 `category_intent` 加分。
- 标签匹配：商品标签匹配 `style`、`scenario`、`gift_for` 加分。
- 热度补充：`sales_count` 或已有 `score` 作为弱加权。
- 库存过滤：真实商品 `stock <= 0` 不进入最终推荐。

- [ ] **Step 2: 编写排序测试**

在 `backend/tests/recommend/test_scoring.py` 中补充：

```python
def test_rank_by_tags_prefers_budget_and_category_match():
    needs = NeedTags(
        budget_min=100,
        budget_max=200,
        category_intent="礼品",
        style="精致",
        scenario="送礼",
        gift_for="女朋友",
    )
    products = [
        RecommendedProduct(
            product_id=1,
            name="匹配商品",
            category="礼品",
            price=188,
            description="适合送礼",
            tags=["精致", "送女友"],
        ),
        RecommendedProduct(
            product_id=2,
            name="不匹配商品",
            category="数码",
            price=599,
            description="普通商品",
            tags=[],
        ),
    ]

    ranked = rank_by_tags(products, needs, limit=2)

    assert ranked[0].product_id == 1
    assert ranked[0].score > ranked[1].score
```

- [ ] **Step 3: 实现最小排序增强**

修改 `backend/app/services/recommend/scoring.py`，保持现有函数名不变，增强 `rank_by_tags(products, needs, limit)` 内部打分逻辑。不要新增复杂抽象。

- [ ] **Step 4: 在语义推荐中保留二次排序**

确认 `backend/app/services/recommend/llm_recommender.py` 中，无论候选来自 Milvus 还是真实商品表，都经过 `rank_by_tags` 做二次排序。

- [ ] **Step 5: 运行排序与语义推荐测试**

Run:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/recommend/test_scoring.py tests/recommend/test_semantic_recommender.py -q
```

Expected: `passed`。

- [ ] **Step 6: 提交**

Run:

```powershell
git add backend/app/services/recommend/scoring.py backend/app/services/recommend/llm_recommender.py backend/app/schemas/recommend.py backend/tests/recommend/test_scoring.py backend/tests/recommend/test_semantic_recommender.py
git commit -m "feat: 增强推荐过滤与排序规则"
```

Expected: 提交只包含排序过滤增强与对应测试。

---

## Task 4: 真实用户画像规划

**Files:**
- Create: `docs/superpowers/plans/2026-06-24-module4-user-profile-extension.md`
- Modify: `docs/data-contracts.md`

- [ ] **Step 1: 定义用户画像最小字段**

画像字段建议：

```json
{
  "user_id": "u_10001",
  "preferred_categories": ["礼品", "数码"],
  "price_min": 100,
  "price_max": 300,
  "recent_product_ids": [101, 102],
  "recent_keywords": ["送礼", "女朋友", "精致"]
}
```

- [ ] **Step 2: 写用户画像扩展文档**

创建 `docs/superpowers/plans/2026-06-24-module4-user-profile-extension.md`，内容包含：

- 为什么不在第二阶段直接强依赖用户画像。
- 用户画像数据来源：订单、浏览、点击、会话关键词。
- 推荐请求如何使用 `user_id` 获取画像。
- 画像不可用时如何保持当前推荐链路可用。

- [ ] **Step 3: 更新数据契约**

在 `docs/data-contracts.md` 的模块 4 推荐契约中补充说明：

- `user_id` 当前为可选字段。
- 第三阶段可通过 `user_id` 查询画像并参与排序。
- 不要求前端在当前阶段必须传画像字段。

- [ ] **Step 4: 文档检查**

Run:

```powershell
Select-String -Path docs\data-contracts.md -Pattern "user_id|用户画像|preferred_categories"
Select-String -Path docs\superpowers\plans\2026-06-24-module4-user-profile-extension.md -Pattern "用户画像|画像不可用|user_id"
```

Expected: 两个命令均能输出匹配行。

- [ ] **Step 5: 提交**

Run:

```powershell
git add docs/data-contracts.md docs/superpowers/plans/2026-06-24-module4-user-profile-extension.md
git commit -m "docs: 规划推荐用户画像扩展"
```

Expected: 提交只包含用户画像规划文档。

---

## Task 5: 召回 + 排序两阶段架构规划

**Files:**
- Create: `docs/superpowers/plans/2026-06-24-module4-recall-rank-architecture.md`
- Modify: `docs/superpowers/plans/2026-06-16-module4-recommend-engine-design.md`

- [ ] **Step 1: 定义两阶段边界**

两阶段职责：

- 召回阶段：负责从 Milvus、热门商品、订单共现中取候选，目标是覆盖率。
- 排序阶段：负责按预算、类目、标签、销量、用户画像、库存等信号排序，目标是相关性。

- [ ] **Step 2: 写架构规划文档**

创建 `docs/superpowers/plans/2026-06-24-module4-recall-rank-architecture.md`，包含：

```text
用户请求
  -> 策略路由
  -> 多路召回：semantic / popular / collaborative
  -> 候选合并与去重
  -> 规则排序
  -> 推荐理由生成
  -> RecommendationResult
```

- [ ] **Step 3: 更新模块 4 设计文档**

在 `docs/superpowers/plans/2026-06-16-module4-recommend-engine-design.md` 的第三阶段部分补充链接：

```markdown
- 召回 + 排序两阶段架构：详见 `2026-06-24-module4-recall-rank-architecture.md`
```

- [ ] **Step 4: 文档检查**

Run:

```powershell
Select-String -Path docs\superpowers\plans\2026-06-24-module4-recall-rank-architecture.md -Pattern "召回阶段|排序阶段|候选合并|RecommendationResult"
Select-String -Path docs\superpowers\plans\2026-06-16-module4-recommend-engine-design.md -Pattern "recall-rank"
```

Expected: 两个命令均能输出匹配行。

- [ ] **Step 5: 提交**

Run:

```powershell
git add docs/superpowers/plans/2026-06-24-module4-recall-rank-architecture.md docs/superpowers/plans/2026-06-16-module4-recommend-engine-design.md
git commit -m "docs: 规划推荐召回排序架构"
```

Expected: 提交只包含召回排序架构规划。

---

## Task 6: 曝光点击反馈闭环规划

**Files:**
- Create: `docs/superpowers/plans/2026-06-24-module4-feedback-loop.md`
- Modify: `docs/data-contracts.md`

- [ ] **Step 1: 定义反馈事件**

最小事件类型：

```json
{
  "event_type": "exposure",
  "user_id": "u_10001",
  "session_id": "s_10001",
  "product_id": 101,
  "strategy": "semantic",
  "position": 1,
  "request_id": "rec_10001",
  "created_at": "2026-06-24T12:00:00+08:00"
}
```

`event_type` 可选值：

- `exposure`
- `click`
- `add_to_cart`
- `purchase`

- [ ] **Step 2: 写反馈闭环规划文档**

创建 `docs/superpowers/plans/2026-06-24-module4-feedback-loop.md`，包含：

- 前端什么时候上报曝光。
- 用户点击商品卡片时如何上报点击。
- 购买或下单成功后如何关联推荐来源。
- 为什么当前阶段只规划契约，不立即影响排序。

- [ ] **Step 3: 更新数据契约**

在 `docs/data-contracts.md` 补充预留接口：

```markdown
#### POST `/api/recommend/events`

推荐反馈事件上报接口，第三阶段用于记录曝光、点击、加购和购买行为。当前阶段为规划接口，不阻塞推荐主链路。
```

- [ ] **Step 4: 文档检查**

Run:

```powershell
Select-String -Path docs\data-contracts.md -Pattern "/api/recommend/events|exposure|click"
Select-String -Path docs\superpowers\plans\2026-06-24-module4-feedback-loop.md -Pattern "曝光|点击|purchase|request_id"
```

Expected: 两个命令均能输出匹配行。

- [ ] **Step 5: 提交**

Run:

```powershell
git add docs/data-contracts.md docs/superpowers/plans/2026-06-24-module4-feedback-loop.md
git commit -m "docs: 规划推荐反馈闭环"
```

Expected: 提交只包含反馈闭环规划。

---

## Task 7: 运营可配置推荐策略规划

**Files:**
- Create: `docs/superpowers/plans/2026-06-24-module4-configurable-strategy.md`
- Modify: `docs/data-contracts.md`

- [ ] **Step 1: 定义最小配置项**

推荐策略配置最小字段：

```json
{
  "scene": "chat",
  "semantic_weight": 0.6,
  "popular_weight": 0.2,
  "collaborative_weight": 0.2,
  "enable_budget_filter": true,
  "enable_stock_filter": true,
  "fallback_strategy": "popular"
}
```

- [ ] **Step 2: 写运营配置规划文档**

创建 `docs/superpowers/plans/2026-06-24-module4-configurable-strategy.md`，包含：

- 哪些策略适合开放给运营配置。
- 哪些策略不适合开放配置，例如数据库连接、Embedding 模型、Milvus collection 名称。
- 配置缺失时如何使用默认值。
- 当前当前阶段如何只做文档预留，不引入后台复杂度。

- [ ] **Step 3: 更新数据契约**

在 `docs/data-contracts.md` 补充第三阶段说明：

```markdown
运营可配置推荐策略属于第三阶段能力，当前不要求前端或 Agent 调用配置接口。推荐主链路继续使用后端默认策略。
```

- [ ] **Step 4: 文档检查**

Run:

```powershell
Select-String -Path docs\superpowers\plans\2026-06-24-module4-configurable-strategy.md -Pattern "semantic_weight|fallback_strategy|默认值"
Select-String -Path docs\data-contracts.md -Pattern "运营可配置推荐策略"
```

Expected: 两个命令均能输出匹配行。

- [ ] **Step 5: 提交**

Run:

```powershell
git add docs/data-contracts.md docs/superpowers/plans/2026-06-24-module4-configurable-strategy.md
git commit -m "docs: 规划运营可配置推荐策略"
```

Expected: 提交只包含运营配置规划。

---

## Task 8: 最终集成验收

**Files:**
- Modify: `docs/superpowers/plans/2026-06-24-module4-next-stage-optimization-plan.md`
- Test: `backend/tests/recommend/`

- [ ] **Step 1: 运行推荐模块测试**

Run:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/recommend -q
```

Expected: 推荐模块测试全部通过。

- [ ] **Step 2: 运行完整后端测试**

Run:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q
```

Expected: 后端测试全部通过。

- [ ] **Step 3: 验证文档关键词**

Run:

```powershell
Select-String -Path docs\superpowers\plans\2026-06-24-module4-next-stage-optimization-plan.md -Pattern "Milvus 商品向量检索|订单共现关联推荐|更多过滤与排序规则|真实用户画像|召回 \\+ 排序两阶段架构|曝光/点击反馈闭环|运营可配置推荐策略"
```

Expected: 输出包含第二阶段和第三阶段全部关键词。

- [ ] **Step 4: 提交最终计划状态**

Run:

```powershell
git add docs/superpowers/plans/2026-06-24-module4-next-stage-optimization-plan.md
git commit -m "docs: 制定模块4下一阶段优化计划"
```

Expected: 提交包含本计划文档。

---

## 成功标准

- 第二阶段三项能力都有明确验收方式：Milvus 商品向量检索、订单共现关联推荐、更多过滤与排序规则。
- 第三阶段四项扩展都有明确规划边界：真实用户画像、召回 + 排序两阶段架构、曝光/点击反馈闭环、运营可配置推荐策略。
- 所有计划任务都有对应文件、验证命令和提交边界。
- 计划不要求一次性实现第三阶段能力，避免影响当前阶段性交付。

## 执行建议

优先执行 Task 1 到 Task 3，因为它们直接提升模块 4 的推荐质量和验收可信度。Task 4 到 Task 7 建议作为企业级扩展能力文档，除非团队时间充裕，否则不建议在当前阶段引入真实用户画像、反馈表或运营配置后台。
