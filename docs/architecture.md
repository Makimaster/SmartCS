# 系统架构

完整架构图与数据流见根目录 [SmartCS_项目规划.md](../SmartCS_项目规划.md) 第二章。

## 分层概览

```
前端 (Vue3 + TS)
  └── /api 代理 ──► FastAPI (API Gateway)
                      ├── api/        路由层（薄，仅做参数校验 + 调 service）
                      ├── services/   业务逻辑（各模块在此开发）
                      │     ├── knowledge/  模块1 RAG
                      │     ├── dialog/     模块2 意图/会话/情感
                      │     ├── business/   模块3 订单/物流/售后/商品
                      │     ├── recommend/  模块4 推荐
                      │     └── agent/      模块5 Agent 编排（串联以上）
                      ├── models/     SQLAlchemy ORM
                      └── core/       中间件/异常/日志/响应
                            │
        ┌─────────────────┼──────────────────┐
     Milvus           PostgreSQL            Redis
   (向量检索)         (业务数据)          (会话/缓存)
```

## 关键约定

- **路由层薄、服务层厚**：`api/` 里不写业务逻辑，只调用 `services/`。
- **统一响应**：正常返回用 `core/response.ok()`；错误抛 `core/exceptions.BizError`。
- **配置集中**：一切配置走 `app/config.py` 的 `settings`，禁止散落硬编码。
- **Agent 是集成点**：模块 5 通过 `agent/tool_registry.py` 把各模块能力注册为工具，
  其它模块只需把自己的服务函数暴露好，由模块 5 接入。
