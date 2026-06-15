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
- `POST /upload` · `DELETE /{doc_id}` · `GET /stats` · `POST /search`

### 模块 3 业务 `/api/business`
- 订单：`POST /order/query` · `GET /order/{id}`
- 物流：`GET /logistics/{order_id}`
- 售后：`POST /ticket/create` · `GET /ticket/{id}` · `GET /ticket/policy/{type}`
- 商品：`GET /products/search` · `GET /products/{id}`

### 模块 4 推荐 `/api/recommend`
- `POST /personalized` · `GET /hot` · `GET /related/{product_id}`

### 模块 6 看板 `/api/dashboard`
- `GET /overview` · `GET /trends` · `GET /intents` · `GET /hot-questions`
