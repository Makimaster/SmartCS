# 数据契约（前后端对接规范）

> 这是全队的「接口宪法」。各模块开发前先在此登记自己的接口入参/出参，
> 改动接口必须同步更新本文档并知会前端（模块 6）。

## 一、统一响应结构

所有非流式接口返回：

```json
{ "code": 0, "message": "success", "data": {} }
```

- `code = 0` 表示成功；非 0 为业务错误码（见后端 `app/core/exceptions.py`）。
- 前端 `src/api/request.ts` 已统一拦截：非 0 自动弹错并 reject。

## 二、分页结构

```json
{ "items": [], "total": 0, "page": 1, "size": 20 }
```

## 三、SSE 流式对话（POST /api/chat/stream 与 GET /api/chat/stream）

两种接口返回相同的 SSE 事件流，区别只是调用方式：

- `POST /api/chat/stream`：请求体入参，适合 `fetch + ReadableStream` 或非浏览器客户端。
- `GET /api/chat/stream`：URL query 入参，适合浏览器原生 `EventSource`。当前前端聊天页使用该方式。

POST 入参：`{ "session_id": "string", "message": "string", "user_id": "string?" }`

GET query：`session_id=string&message=string&user_id=string?`

事件流（`event:` + `data:`）：

| event | data | 说明 |
|-------|------|------|
| thinking | 文本 | Agent 思考过程（可选展示）|
| tool_call | 文本 | 正在调用工具，如"正在查询您的订单..." |
| token | 单字/片段 | 逐字推送回复 |
| recommend | JSON | 推荐商品卡片结构化数据 |
| escalate | JSON | 转人工通知 |
| done | JSON | 对话结束 `{session_id}` |

## 四、各模块接口清单

> 占位，待各模块 owner 填写详细字段。当前路由桩见 `backend/app/api/`。

### 模块 1 知识库 `/api/knowledge`

**接口清单**
- `POST /upload`（multipart 文件，`.md/.txt/.json/.csv`）→ `{filename, chunk_count, inserted, status}`；同名文件重传幂等（先删旧版本再入库）
- `DELETE /{doc_id}` → `{doc_id, deleted}`
- `POST /batch-delete`，入参 `{ids:["doc_id"]}` → `{requested_count, deleted_count, failed_ids}`
- `DELETE /source/{source_file}` → `{source_file, deleted_count}`
- `GET /stats` → `{total, by_category}`
- `POST /search`，入参 `{query, top_k=5(1..50), category?}` → `{query, results:[{question, answer, category, score, metadata}]}`

**类目词表（跨模块强约定）**
`category` 是 Milvus partition key，过滤时**精确匹配**以下 5 个中文串之一，传其它值会过滤为空且不报错：

```
产品 / 物流 / 售后 / 支付 / 其他
```

> 模块 2（意图/槽位）与模块 5（Agent）在调用检索传 `category` 时，必须用上述词表，不要自造英文或近义词。

**Agent 工具契约（供模块 5）**
- `search_faq` 的 handler = `app.services.knowledge.retriever.retrieve(query: str, top_k: int = 5, category: str | None = None)`
- 返回 `list[RetrievedDoc]`（dataclass：`question/answer/category/score/metadata`）。模块 5 包装为工具结果时需自行序列化为 JSON（可参照 `POST /search` 的转换样板）。
- 无结果 / 低分不可答时返回空列表，上层据此回复"暂时无法回答"，**禁止幻觉**。
- `retrieve` 目前不接收对话历史；多轮指代消解由模块 5 在调用前自行改写 query，或后续再扩展该参数。

**待办（依赖他人，非模块 1 范围）**
- 模块 1 当前在 `query_optimizer` / `retriever` / `api/knowledge` 三处各自 `new AsyncOpenAI`。待组长把 `app/services/llm/client.py` 的统一客户端落地后，这三处迁移到共享客户端。

### 模块 3 业务 `/api/business`
- 订单：`POST /order/query` · `GET /order/{id}`
- 物流：`GET /logistics/{order_id}`
- 售后：`POST /ticket/create` · `GET /tickets` · `GET /ticket/{id}` · `GET /ticket/policy/{type}`
- 商品：`GET /products/search` · `GET /products/{id}`

#### 3.1 `POST /order/query` 按手机号查订单
入参：`{ "phone": "138xxxx1234", "limit": 10 }`
出参 data：
```json
{
  "phone": "138xxxx1234",
  "orders": [
    {
      "order_id": 1001, "user_id": 5, "total_amount": 388.0,
      "status": "已发货",
      "created_at": "2026-06-14T12:00:00+00:00",
      "updated_at": "2026-06-14T12:00:00+00:00",
      "items": [
        {"product_id": 22, "product_name": "透明防摔手机壳", "quantity": 2, "unit_price": 39.0}
      ]
    }
  ]
}
```
未匹配到用户时返回 `orders: []`。

#### 3.2 `GET /order/{order_id}` 单订单详情
出参 data：同上 `orders[i]` 结构。订单不存在 → 404 `40400`。

#### 3.3 `GET /logistics/{order_id}` 物流轨迹
出参 data：
```json
{
  "order_id": 1001,
  "carrier": "顺丰速运",
  "tracking_no": "SF123456789012",
  "status": "已发货",
  "estimated_delivery": "2026-06-18T12:00:00+00:00",
  "tracks": [
    {"time": "...", "status": "已揽件", "location": "顺丰揽收点"},
    {"time": "...", "status": "运输中", "location": "上海"}
  ]
}
```
未发货 / 无物流记录 → 404。

#### 3.4 `POST /ticket/create` 创建售后工单
入参：`{ "user_id": 5, "type": "return"|"exchange"|"refund"|"complaint",
        "order_id": 1001?, "description": "...", "sentiment_score": 1-5? }`
出参 data：`{ "ticket_id": 7, "status": "pending" }`

#### 3.5 `GET /ticket/{ticket_id}` 查工单进度
出参 data：
```json
{
  "ticket_id": 7, "order_id": 1001, "user_id": 5,
  "type": "return", "status": "processing",
  "description": "...", "sentiment_score": 2,
  "created_at": "...", "updated_at": "..."
}
```

#### 3.6 `GET /ticket/policy/{type}` 查售后政策
出参 data：
```json
{
  "type": "return", "title": "退货政策", "content": "...",
  "duration_days": 7, "freight_bearer": "buyer"
}
```

#### 3.7 `GET /products/search` 商品搜索（分页）
入参 query：`keyword, category, min_price, max_price, page=1, size=20`
出参 data：`{ "items": [...], "total": 0, "page": 1, "size": 20 }`
单项结构：`{product_id, name, category, price, stock, sales_count, description, image_url}`

#### 3.8 `GET /products/{product_id}` 商品详情
出参 data：同 `items[i]` 结构。不存在 → 404。

### 模块 4 推荐 `/api/recommend`

#### POST `/personalized`

个性化推荐主入口，供 Agent Tool 和前端聊天页调用。

请求体：

```json
{
  "conversation_history": [
    { "role": "user", "content": "有没有适合送女朋友的礼物，预算200左右" }
  ],
  "current_query": "有没有适合送女朋友的礼物，预算200左右",
  "user_id": "u_10001",
  "scene": "chat",
  "limit": 5,
  "category": null,
  "price_min": null,
  "price_max": null
}
```

响应 `data`：

```json
{
  "request_id": "rec_10001",
  "strategy": "semantic",
  "reason": "根据你的预算和送礼场景，我优先挑选了几款适合送女朋友的精致礼品。",
  "need_tags": {
    "budget_min": 150,
    "budget_max": 250,
    "gender_target": null,
    "age_group": null,
    "style": "精致",
    "scenario": "送礼",
    "category_intent": "礼品",
    "gift_for": "女朋友",
    "must_have": [],
    "avoid": []
  },
  "products": [
    {
      "product_id": 101,
      "name": "香薰蜡烛礼盒",
      "category": "礼品",
      "price": 188,
      "description": "小众香型，适合纪念日赠礼",
      "tags": ["送女友", "精致", "治愈"],
      "image_url": "https://example.com/products/101.png",
      "stock": 20,
      "score": 0.92,
      "reason": "价格合适，风格贴合送礼需求"
    }
  ],
  "alternatives": [],
  "debug_info": {
    "fallback": false,
    "retrieval_count": 20,
    "filtered_count": 5,
    "route_reason": "用户需求可结构化，使用语义推荐"
  }
}
```

字段说明：

- `request_id`：本次推荐请求 ID，前端曝光/点击上报必须原样带回。
- `products`：严格命中当前明确商品对象或品类的正式推荐商品。
- `alternatives`：严格命中为空时的替代方向，前端需弱化展示，不能当作正式命中商品。
- `stock`：真实商品库存，可能为 `null`；默认排序会过滤无库存商品。
- `user_id`：可选字段。传入后后端可基于推荐反馈事件生成用户画像，作为排序弱信号。

请求体可选策略配置 `strategy_config`，不传则使用后端默认值：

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

运营可配置推荐策略属于第三阶段能力，当前不要求前端或 Agent 调用配置接口。推荐主链路继续使用后端默认策略。

#### POST `/api/recommend/events`

推荐反馈事件上报接口，用于记录曝光、点击、加购和购买行为。前端聊天页在推荐卡片展示时上报 `exposure`，用户点击商品卡片时上报 `click`；上报失败不应影响聊天主链路。

请求体：

```json
{
  "event_type": "exposure",
  "request_id": "rec_10001",
  "session_id": "s_10001",
  "user_id": "u_10001",
  "product_id": 101,
  "strategy": "semantic",
  "position": 1
}
```

`event_type` 可选：`exposure` / `click` / `add_to_cart` / `purchase`。

去重口径：`exposure` 按 `request_id + product_id + position + session_id/user_id` 记录卡位曝光；`click` / `add_to_cart` / `purchase` 按 `request_id + product_id + session_id/user_id` 幂等，避免重复点击刷高统计。

响应 `data`：

```json
{ "accepted": true, "event_id": "reve_xxx" }
```

#### GET `/api/recommend/events/stats?hours=24`

推荐反馈统计，供运营分析和推荐效果联调用。

响应 `data`：

```json
{
  "hours": 24,
  "total": 13,
  "by_type": {"exposure": 10, "click": 3},
  "ctr": 0.3,
  "purchase_rate": 0.0
}
```

#### GET `/api/recommend/users/{user_id}/profile?limit=20`

推荐用户画像查询接口。画像来自推荐反馈事件，当前作为个性化排序弱信号；画像不可用时，热门推荐仅处理冷启动/明确热门请求，语义推荐仍按当前请求做语义召回，不用热门商品兜底。

响应 `data`：

```json
{
  "user_id": "u_10001",
  "preferred_categories": ["食品", "3C数码"],
  "recent_product_ids": [101, 201],
  "price_min": 99.0,
  "price_max": 399.0
}
```

#### GET `/hot?category=礼品&limit=10`

热门推荐。`category` 可为空，`limit` 默认 10。

响应 `data`：

```json
{
  "products": [
    {
      "product_id": 102,
      "name": "星黛露毛绒公仔",
      "category": "礼品",
      "price": 159,
      "description": "高颜值毛绒公仔，适合女生和情侣送礼。",
      "tags": ["送女友", "高颜值", "治愈"],
      "image_url": "https://example.com/products/102.png",
      "score": 5.98,
      "reason": "近期销量 1180，评分 4.8，适合作为热门推荐。"
    }
  ]
}
```

#### GET `/related/{product_id}?limit=5`

关联推荐。用于“类似款”“搭配款”“买了这个还适合买什么”等场景。

响应 `data`：

```json
{
  "products": [
    {
      "product_id": 103,
      "name": "定制刻字手链",
      "category": "礼品",
      "price": 129,
      "description": "支持刻字，适合纪念日表达心意。",
      "tags": ["送女友", "精致", "小众"],
      "image_url": "https://example.com/products/103.png",
      "score": 10.0,
      "reason": "真实订单共现 10 次，常与当前商品一起购买。"
    }
  ]
}
```

#### POST `/products/rebuild-embeddings`

开发/运维辅助接口。用于从 PostgreSQL 的 `products` 表读取商品，调用 Embedding 服务生成向量，并写入 Milvus 的 `product_embeddings` 集合。该接口不面向普通用户聊天流程；初始化或商品数据批量更新后由开发者手动触发。

响应 `data`：

```json
{
  "rebuilt_count": 500
}
```

### 模块 6 看板 `/api/dashboard`
- `GET /overview` · `GET /trends` · `GET /intents` · `GET /hot-questions` · `GET /sentiment-trend`

当前看板为联调口径，部分指标来自订单、工单、Redis 会话统计或兜底估算：

- 今日对话量：当前用今日订单数近似。
- 自动解决率：当前用订单数与工单数估算。
- 平均响应时间：当前用订单创建/更新时间差估算。
- 满意度：当前用商品销量估算。
- 热点问题：当前用热销商品生成问题列表。
- 情感趋势：优先读取 Redis 会话情感分，无数据时返回兜底趋势。

企业级真实运营口径需要接入会话、消息、意图、工具调用、情感、满意度和转人工事件表后替换上述估算。
