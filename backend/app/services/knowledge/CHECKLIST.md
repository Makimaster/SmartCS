# 模块 1 完善流程

**原则**：最小侵入，依序打补丁。

## 顺序

1. **`prompts/rewrite_query.md`** ✅ — 电商场景适配（few-shot 示例、中文电商语境、6条改写规则）
2. **`prompts/evaluate_result.md`** ✅ — 检索质量自评（判断标准、few-shot 示例、JSON 输出）
3. **`retriever.py`** ✅ — 质量过滤处加入 `_evaluate_quality()`，top score < 0.5 时 LLM 二次判定
4. **`api/knowledge.py`** ✅ — `_infer_categories()` 批量 LLM 分类 + 关键词回退
5. **端到端验证** ✅ — 语法校验通过，待 Milvus/Redis/LLM 服务就绪后联调

> 总改动：2 个 `.md` + 2 个 `.py`，约 60 行新代码（含提示词文本）。
