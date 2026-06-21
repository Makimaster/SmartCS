# 模块 2：意图识别与多轮对话管理

> **核心目标**：精准识别用户意图，管理多轮对话状态，确保对话连贯自然。

---

## 文件结构

```
backend/app/services/dialog/
├── __init__.py              # 统一导出（26 个公开 API）
├── intents.py               # 意图分类体系（6 种意图枚举）
├── intent_router.py         # 意图路由 + 槽位填充 + 意图统计
├── state_machine.py         # 对话状态机 + 追问文本生成
├── session_manager.py       # Redis 会话管理
├── sentiment_analyzer.py    # 情感分析（LLM + 关键词双轨）
├── escalation.py            # 转人工判断 + 工单生成 + 对话摘要
└── prompts/
    ├── intent_classify.md   # 意图分类 Prompt（16 个 Few-shot 示例）
    ├── slot_filling.md      # 槽位填充 Prompt（7 个示例）
    ├── sentiment.md         # 情感分析 Prompt（10 个示例）
    └── summary.md           # 对话摘要 Prompt（3 个示例）
```

---

## 一、意图识别（2.1）

### 1.1 意图分类体系

6 种意图定义在 `intents.py`：

| 意图 | 枚举值 | 典型场景 |
|------|--------|----------|
| FAQ 咨询 | `FAQ_QUERY` | 产品材质、退换货政策、尺码表 |
| 订单查询 | `ORDER_STATUS` | 查发货、查物流、查订单 |
| 售后处理 | `AFTER_SALES` | 退货/换货/退款/投诉 |
| 商品推荐 | `PRODUCT_RECOMMEND` | 求推荐、求对比 |
| 闲聊 | `CHITCHAT` | 问候、感谢、道别 |
| 转人工 | `ESCALATE_HUMAN` | 要求人工客服 |

**降级策略**：置信度 < 0.6 时自动降级为 `FAQ_QUERY`，防止错误路由。

### 1.2 意图路由器

```python
from app.services.dialog import classify, fill_slots, IntentResult

# 意图分类（LLM + Few-shot）
result: IntentResult = await classify(
    message="我的订单到哪了？13812341234",
    history=[...],   # 可选：对话历史
)
print(result.intent)      # Intent.ORDER_STATUS
print(result.confidence)  # 0.92

# 槽位填充：从用户话术中提取关键信息
slots = await fill_slots(
    message="我的订单到哪了？13812341234",
    intent=Intent.ORDER_STATUS,
)
# → {"phone": "13812341234", "order_id": None, "product_name": None, ...}
```

**提取的 8 个槽位**：`order_id`、`phone`、`product_name`、`price_min`、`price_max`、`category`、`reason`、`tracking_no`

### 1.3 意图统计（供数据看板）

```python
from app.services.dialog import record_intent, get_intent_stats

# 每次意图识别后记录（自动写入 Redis）
await record_intent(Intent.ORDER_STATUS)

# 查询最近 24 小时各意图触发次数
stats = await get_intent_stats(hours=24)
# → {"FAQ_QUERY": 120, "ORDER_STATUS": 45, ...}
```

---

## 二、多轮对话管理（2.2）

### 2.1 对话状态机

8 种状态，完整流转路径：

```
                        ┌─────────────────────────┐
                        │      用户新消息           │
                        └───────────┬─────────────┘
                                    ▼
  IDLE ──start──▶ GREETING ──message──▶ INTENT_DETECTED
                                            │
               ┌────────────────────────────┼──────────────────────────┐
               ▼                            ▼                          ▼
        (闲聊/FAQ/推荐)              (缺槽位 → 追问)            (转人工)
        no_action_needed             slots_missing               escalate
               │                            │                          │
               ▼                            ▼                          │
          RESPONSE ◀───────────┬──── SLOT_FILLING ────ask_clarification──▶ CLARIFICATION
               ▲               │         │                        still_unclear │
               │               │ (max 3轮)│                                      │
               │               │    max_retries                                  │
               │               └─────────────────────────────────────────────────┘
               │
               │  continue（用户继续提问）
               │
          INTENT_DETECTED
```

### 2.2 会话管理

会话存储在 Redis，结构如下：

```json
{
  "session_id": "abc123",
  "current_state": "SLOT_FILLING",
  "slots": {
    "phone": "13812341234",
    "order_id": null, ...
  },
  "history": [
    {"role": "user", "content": "查订单", "timestamp": "..."},
    {"role": "assistant", "content": "请问您的手机号？", "timestamp": "..."}
  ],
  "context": {
    "intent": "ORDER_STATUS",
    "sentiment_history": [3],
    "fail_count": 0,
    "slot_fill_count": 1
  }
}
```

核心 API：

```python
from app.services.dialog import (
    get_session, save_session, append_turn, get_history,
    update_slots, update_state, update_context, delete_session,
)

# 读取 / 自动创建会话
session = await get_session("session_001")

# 追加对话（自动裁剪到 10 轮）
await append_turn("session_001", "user", "我的订单到哪了？")

# 获取纯对话历史（供 LLM 调用）
history = await get_history("session_001")

# 更新槽位 / 状态 / 上下文
await update_slots("session_001", {"phone": "13812341234"})
await update_state("session_001", "ACTION")
await update_context("session_001", intent="ORDER_STATUS", fail_count=0)
```

**策略**：
- TTL：30 分钟无活动自动清理（`SESSION_TTL_SECONDS = 1800`）
- 窗口：保留最近 10 轮对话（`MAX_DIALOG_TURNS = 10`）

### 2.3 槽位填充追问

当必填槽位缺失时，自动生成自然追问：

```python
from app.services.dialog import get_missing_slots, generate_slot_question

# 检测缺失槽位
missing = get_missing_slots(Intent.ORDER_STATUS, {})
# → ["phone"]

# 生成追问文本（模板化，零延迟）
question = generate_slot_question(["phone"])
# → "请问您的手机号是多少？"

# 或使用 LLM 增强版（更人性化，适合高频槽位）
from app.services.dialog import generate_slot_question_llm
question = await generate_slot_question_llm(
    missing_slots=["phone"],
    intent=Intent.ORDER_STATUS,
    message="查一下我的订单",
)
```

追问策略：
- 最多 3 轮追问（`MAX_SLOT_RETRIES = 3`）
- 超限后降级为 FAQ 或建议转人工
- ORDER_STATUS 特殊处理：phone 或 order_id 其一即可

### 2.4 对话摘要

会话结束时自动生成摘要，供持久化存储：

```python
from app.services.dialog import generate_summary

summary = await generate_summary(history)
# → {
#     "user_question": "查询物流进度",
#     "resolution": "通过手机号查到订单，告知预计送达时间",
#     "satisfaction_estimate": "高",
#     "intent_chain": ["ORDER_STATUS", "RESOLVED"],
#     "key_info": {"order_id": "20240615001", "phone": "13812341234"}
# }
```

---

## 三、情感识别与转人工（2.3）

### 3.1 情感分析

双轨分析 = LLM 语义打分 + 关键词规则匹配：

```python
from app.services.dialog import analyze, is_negative

# 返回 1-5 情感分（1=极度不满，5=非常满意）
score = await analyze("等了三天还没发货，太慢了")
# → 2

# 判断是否负面
is_negative(score)  # → True (score ≤ 2)
```

**关键词检测**：
- 强负面：垃圾、骗子、投诉、举报、欺骗、坑人、差评、态度恶劣
- 负面：退款、退货、不满意、太慢、等了很久、质量差
- 正面：谢谢、好评、推荐、满意、喜欢、很好

LLM 不可用时自动回退到关键词规则。

### 3.2 转人工触发

3 个触发条件（满足任一）：

```python
from app.services.dialog import should_escalate, is_explicit_escalate

should, reason = should_escalate(
    sentiment_history=[2, 1],   # 最近情感分
    message="转人工！",          # 用户消息
    fail_count=2,               # Agent 失败轮次
)
# → (True, "用户明确要求转人工") 或 (True, "连续 2 轮情感分偏低")
```

| 条件 | 触发规则 | 说明 |
|------|----------|------|
| 情感恶化 | 连续 2 轮 ≤ 2 分 | 自动转人工 |
| 明确要求 | "转人工""人工客服"等 | 立即转接 |
| Agent 无解 | 连续 3 轮无法处理 | 降级转人工 |

### 3.3 工单生成

转人工时自动创建工单：

```python
from app.services.dialog import create_handoff_ticket

ticket = await create_handoff_ticket(
    db=db_session,
    user_id=42,
    session_id="session_001",
    reason="用户要求转人工",
    history=[...],
    sentiment_score=1,
)
# → Ticket 实例已持久化到 PostgreSQL
```

工单包含：用户 ID、对话摘要、情感分、紧急程度（high/medium/low）、转人工原因。

---

## 四、集成指南（供模块 5 调用）

模块 5（Agent 编排引擎）的典型调用流程：

```python
from app.services.dialog import (
    classify, fill_slots, IntentResult,
    get_session, append_turn, update_slots, update_state, update_context,
    get_missing_slots, generate_slot_question, is_slots_complete,
    intent_to_event, next_state, determine_slot_filling_event,
    analyze, should_escalate, is_explicit_escalate,
    create_handoff_ticket, generate_summary, record_intent,
)

async def handle_message(session_id: str, message: str, db):
    session = await get_session(session_id)
    history = [{"role": h["role"], "content": h["content"]}
               for h in session["history"]]

    # 1. 情感分析
    sentiment = await analyze(message)

    # 2. 转人工判断
    escalate_flag, reason = should_escalate(
        sentiment_history=[sentiment],
        message=message,
        fail_count=session["context"]["fail_count"],
    )
    if escalate_flag:
        await create_handoff_ticket(db, None, session_id, reason, history, sentiment)
        return "正在为您转接人工客服..."

    # 3. 意图分类 + 统计
    result: IntentResult = await classify(message, history)
    await record_intent(result.intent)

    # 4. 槽位填充 + 追问
    slots = await fill_slots(message, result.intent, history)
    await update_slots(session_id, slots)

    if not is_slots_complete(result.intent, slots):
        missing = get_missing_slots(result.intent, slots)
        question = generate_slot_question(missing)
        return question

    # 5. 执行动作（由模块 5 调度工具调用）
    # ...

    # 6. 追加对话
    await append_turn(session_id, "user", message)
    await append_turn(session_id, "assistant", reply)
```

---

## 五、测试

### 运行测试

```bash
cd backend
pytest tests/test_dialog.py -v
```

### 测试覆盖（79 个用例）

| 测试类 | 用例数 | 覆盖内容 |
|--------|:------:|----------|
| `TestStateMachine` | 17 | 所有状态转移路径 |
| `TestIntentToEvent` | 7 | 意图→事件映射 |
| `TestSlotsComplete` | 10 | 槽位完整度判断 |
| `TestSlotFillingRetry` | 5 | 追问次数控制 |
| `TestMissingSlots` | 6 | 缺失槽位检测 |
| `TestSlotQuestion` | 6 | 追问文本生成 |
| `TestKeywordScore` | 7 | 关键词情感打分 |
| `TestIsNegative` | 2 | 负面判断 |
| `TestShouldEscalate` | 5 | 转人工 3 条件 |
| `TestIsExplicitEscalate` | 2 | 明示转人工检测 |
| `TestUrgencyLevel` | 3 | 紧急程度判定 |
| `TestParseJsonResponse` | 6 | LLM JSON 解析 |
| `TestIntentEnum` | 3 | 意图枚举完整性 |

---

## 六、依赖

模块 2 依赖以下已实现或基础设施组件：

| 组件 | 文件 | 说明 |
|------|------|------|
| LLM 客户端 | `app/services/llm/client.py` | OpenAI 兼容协议（已实现） |
| Redis | `app/db/redis_client.py` | 会话存储（已实现） |
| PostgreSQL | `app/db/session.py` | 工单持久化（已定义模型） |
| 配置 | `app/config.py` | TTL / 窗口大小等（已配置） |
| Ticket 模型 | `app/models/ticket.py` | ORM 模型（已定义） |

**Python 依赖**：`openai`、`redis`、`sqlalchemy`（均在 `requirements.txt` 中声明）。

---

> 📌 **状态**：✅ 全部完成，79/79 测试通过，已交付模块 5 集成。
