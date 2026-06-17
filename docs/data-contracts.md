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

## 三、SSE 流式对话（POST /api/chat/stream）

入参：`{ "session_id": "string", "message": "string", "user_id": "string?" }`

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
- 售后：`POST /ticket/create` · `GET /ticket/{id}` · `GET /ticket/policy/{type}`
- 商品：`GET /products/search` · `GET /products/{id}`

### 模块 4 推荐 `/api/recommend`
- `POST /personalized` · `GET /hot` · `GET /related/{product_id}`

### 模块 6 看板 `/api/dashboard`
- `GET /overview` · `GET /trends` · `GET /intents` · `GET /hot-questions`
