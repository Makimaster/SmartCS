# 模块 4 智能推荐引擎实施计划

> **给 Agent 执行者：** 必须使用子技能：`superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，按任务逐项执行本计划。步骤使用复选框（`- [ ]`）语法进行进度跟踪。

**目标：** 构建一个 Mock 优先、具备企业级形态的推荐引擎，支持热门推荐、会话理解型语义推荐、关联商品推荐，并为 Agent 和前端集成提供稳定 API 契约。

**架构：** API 层保持轻薄，只委托 `app.services.recommend` 完成业务逻辑。Pydantic Schema 定义稳定契约，Mock 商品目录保证在真实数据就绪前也能完成完整业务验证，策略路由负责在语义推荐、关联推荐和热门推荐之间选择，并提供安全兜底。该设计为 PostgreSQL 商品数据、Milvus 商品向量、LLM 需求提取和订单明细共现统计保留替换点。

**技术栈：** FastAPI、Pydantic v2、SQLAlchemy async、pytest、pytest-asyncio、现有 `ok()` 响应封装、现有项目服务层结构。

---

## Git 策略

当前已进入代码开发阶段。每完成一个子任务并通过该任务要求的测试后，必须立即提交本地 git，避免后续任务引入回归时无法追溯。

提交要求：

- 每个子任务单独提交，不把多个子任务混在同一个提交里。
- 提交前运行该任务要求的测试，测试不通过不得提交。
- 提交说明使用中文，描述要具体说明本次完成的能力。
- 提交前使用 `git status --short` 确认只包含本任务相关文件；如果出现无关改动，先停下来确认。

---

## 每次执行任务前必读文档

每次开始执行一个子任务前，先阅读以下文档，确认项目规范、协作约束和最新记忆：

- `CLAUDE.md`：项目级开发规则，尤其是“最小化原则”“外科手术式改动”“目标驱动执行”。
- `MEMORY.md`：跨会话记忆和已知陷阱，尤其是 Git 提交规范。
- `docs/2026-06-16-module4-recommend-engine-design.md`：模块 4 设计规格。
- `docs/data-contracts.md`：全队接口契约，修改 API 时必须同步更新。

---

## 参考文档

- 设计规格：`docs/2026-06-16-module4-recommend-engine-design.md`
- 现有数据契约：`docs/data-contracts.md`
- 后端架构：`docs/architecture.md`
- 团队记忆：`MEMORY.md`
- 项目规则：`CLAUDE.md`
- 当前 API 骨架：`backend/app/api/recommend.py`
- 当前服务层骨架：`backend/app/services/recommend/`
- Docker 编排：`docker-compose.yml`
- 后端镜像：`backend/Dockerfile`
- 后端依赖：`backend/requirements.txt`
- 后端环境模板：`backend/.env.example`

---

## Docker 与测试策略

### 依赖与版本判断

当前 Docker 相关基础是合理的：

- Python 使用 `python:3.11-slim`，与项目规划的 Python 3.11 对齐。
- PostgreSQL 使用 `postgres:16-alpine`，版本较新且适合企业级原型。
- Redis 使用 `redis:7-alpine`，稳定且轻量。
- Milvus 使用 `milvusdb/milvus:v2.5.3`，与 `backend/requirements.txt` 中 `pymilvus==2.5.3` 对齐。
- FastAPI、Pydantic、SQLAlchemy、pytest、pytest-asyncio 已在 `backend/requirements.txt` 中声明，足够支撑模块 4 当前实现。

当前模块 4 的 Mock-first 实现不强依赖真实 PostgreSQL / Redis / Milvus，因此单元测试可以不经过 Docker；但最终集成验证必须经过 Docker，确认容器内依赖、环境变量和服务启动方式可用。

### 后端 Docker 部署方式

首次部署或依赖变化后运行：

```bash
cp backend/.env.example backend/.env
# 按需填写 LLM_API_KEY；模块 4 Mock-first 阶段不依赖真实 LLM 调用

docker compose build backend
docker compose up -d postgres redis milvus backend
```

验证后端容器健康：

```bash
docker compose ps
docker compose logs backend --tail=100
curl http://localhost:8000/health
```

预期：

- `backend` 容器处于 running / healthy 状态；
- `/health` 返回 `status: ok`；
- 后端日志没有依赖导入错误。

### 测试是否必须经过 Docker

分层测试策略如下：

1. **开发期单元测试**：可以直接在本地运行 `cd backend && pytest tests/recommend -v`，速度快，适合 TDD。
2. **任务完成测试**：每个子任务按计划运行对应 pytest；通过后提交本地 git。
3. **集成验证**：涉及 API、依赖或 Docker 配置变更后，必须运行 Docker 后端验证。
4. **最终验收**：必须至少跑一次 `docker compose up -d postgres redis milvus backend`，并验证 `/health` 和推荐接口。

因此，“测试环境完全不经过 Docker”不合理；但“每个单元测试都必须进 Docker”也不必要。推荐策略是：本地 pytest 做快速开发闭环，Docker 做阶段性集成验收。

### 本地没有依赖环境时如何测试

如果本地没有 Python 3.11、虚拟环境或 `backend/requirements.txt` 依赖，直接运行 `pytest` 会失败。这类失败属于环境问题，不代表业务代码错误。

本地环境可用时运行：

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
pytest tests/recommend -v
```

本地依赖不完整或团队需要统一环境时，使用 Docker 运行测试：

```bash
docker compose build backend
docker compose run --rm backend pytest tests/recommend -v
```

### API 路由可读性要求

实现 `backend/app/api/recommend.py` 时，每个路由装饰器必须显式写 `name` 和 `description`，方便 Swagger、ReDoc 和代码阅读。示例：

```python
@router.post(
    "/personalized",
    name="个性化推荐",
    summary="个性化推荐",
    description="根据会话上下文选择推荐策略并返回商品列表、推荐理由和需求标签。",
)
```

---

## 文件结构

### 新建文件

- `backend/pytest.ini`  
  pytest 配置，开启 `asyncio_mode = auto`，让 `@pytest.mark.asyncio` 异步测试可直接运行。

- `backend/tests/recommend/__init__.py`  
  让 `tests/recommend` 成为可被 pytest 发现的测试包。

- `backend/tests/recommend/conftest.py`  
  覆盖 `get_db` 依赖，使 API 层测试在 Mock-first 阶段无需真实 PostgreSQL 即可运行。

- `backend/app/schemas/recommend.py`  
  API 层与服务层共享的 Pydantic 请求/响应模型。

- `backend/app/services/recommend/mock_catalog.py`  
  确定性的 Mock 商品目录及辅助函数，在模块 3 提供完整商品标签/评分前使用。

- `backend/app/services/recommend/scoring.py`  
  用于标签重叠计算、预算过滤和商品排序的小型纯函数。

- `backend/tests/recommend/test_schemas.py`  
  推荐请求/响应模型的契约测试。

- `backend/tests/recommend/test_mock_catalog.py`  
  Mock 商品覆盖范围与标准化测试。

- `backend/tests/recommend/test_scoring.py`  
  标签评分、价格过滤和排序测试。

- `backend/tests/recommend/test_hot_recommender.py`  
  热门推荐行为测试。

- `backend/tests/recommend/test_need_extraction.py`  
  规则优先需求提取测试。

- `backend/tests/recommend/test_semantic_recommender.py`  
  会话理解型推荐测试。

- `backend/tests/recommend/test_collaborative.py`  
  关联商品推荐测试。

- `backend/tests/recommend/test_strategies.py`  
  策略路由与兜底测试。

- `backend/tests/recommend/test_recommend_api.py`  
  `/api/recommend` 端点的 API 层测试。

- `backend/tests/recommend/test_product_embedding.py`  
  商品向量文本构建和重建数量测试。

### 修改文件

- `backend/app/api/recommend.py`  
  用 Schema 替换本地请求类，注入数据库会话，并调用服务层。

- `backend/app/services/recommend/hot_recommender.py`  
  先基于 Mock 商品目录实现热门推荐，并保留数据库升级接缝。

- `backend/app/services/recommend/llm_recommender.py`  
  实现规则优先的需求提取和语义推荐链路。

- `backend/app/services/recommend/collaborative.py`  
  基于同类目/标签重叠和 Mock 共购信号实现关联推荐。

- `backend/app/services/recommend/strategies.py`  
  实现策略路由与兜底。

- `backend/app/services/recommend/product_embedding.py`  
  实现商品文本构建，以及 Mock 安全的同步/重建行为。

- `backend/app/services/recommend/prompts/need_extraction.md`  
  记录未来 LLM 需求提取 Prompt 契约。

- `backend/app/services/recommend/prompts/product_recommend.md`  
  记录推荐理由生成 Prompt 契约。

- `docs/data-contracts.md`  
  扩展模块 4 契约细节，使其他成员无需阅读代码即可集成。

---

## 任务 0：测试基建

**背景：** 本计划中 Task 4/5/6/7/8/10 的测试均使用 `@pytest.mark.asyncio`，而 `backend/` 下当前没有任何 pytest 配置文件。`pytest-asyncio` 默认是 `strict` 模式，没有全局配置时这些异步测试不会执行业务代码，而是直接报 "async def functions are not natively supported"，导致后续每个任务"步骤 2 确认失败"看到的错误与预期（`NotImplementedError` 等）对不上。此外 Task 9 的 API 测试通过 `TestClient` 调用注入了 `Depends(get_db)` 的路由，而 `get_db` 会连接真实 PostgreSQL；Mock-first 阶段必须覆盖该依赖。本任务一次性把测试基建补齐。

**文件：**
- 新建： `backend/pytest.ini`
- 新建： `backend/tests/recommend/__init__.py`
- 新建： `backend/tests/recommend/conftest.py`

- [ ] **步骤 1：创建 pytest 配置**

创建 `backend/pytest.ini`:

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
```

- [ ] **步骤 2：创建测试包初始化文件**

创建空文件 `backend/tests/recommend/__init__.py`（保持与现有 `backend/tests/__init__.py` 一致，使测试可被发现）。

- [ ] **步骤 3：创建依赖覆盖 conftest**

创建 `backend/tests/recommend/conftest.py`:

```python
"""推荐模块测试夹具。

Mock-first 阶段服务层不真正使用数据库会话，但 API 路由通过 Depends(get_db)
注入，而 get_db 会连接真实 PostgreSQL。这里覆盖该依赖，让 API 测试在无 DB
环境下也能运行。
"""
from app.db.session import get_db
from app.main import app


async def _override_get_db():
    yield None


app.dependency_overrides[get_db] = _override_get_db
```

- [ ] **步骤 4：验证基建可用**

运行：

```bash
cd backend && pytest tests/test_health.py -v
```

预期：`test_health` 通过，确认 pytest 配置和现有应用未被破坏。

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/pytest.ini backend/tests/recommend/__init__.py backend/tests/recommend/conftest.py
git commit -m "test: 新增推荐模块测试基建（asyncio 配置与 get_db 覆盖）"
```

预期：提交成功；提交内容只包含测试基建文件。

---

## 任务 1：推荐 Schema

**文件：**
- 新建： `backend/app/schemas/recommend.py`
- 测试： `backend/tests/recommend/test_schemas.py`

> **过渡期说明：** 现有 `backend/app/api/recommend.py` 内已存在一个同名的本地 `PersonalizedRequest`（仅 `conversation_history: list[dict]` 和 `user_id` 两个字段）。本任务在 `app/schemas/recommend.py` 新建的 `PersonalizedRequest` 字段更完整。Task 1～8 期间两者并存：API 仍用旧的本地类，服务层和测试用新的 Schema 类，互不冲突（导入路径不同）。Task 9 接线 API 时会删除 `api/recommend.py` 里的旧本地类，统一改用 `app.schemas.recommend.PersonalizedRequest`。本任务不要改动 `api/recommend.py`。

- [ ] **步骤 1：编写失败的 Schema 测试**

创建 `backend/tests/recommend/test_schemas.py`:

```python
from app.schemas.recommend import (
    ChatMessage,
    NeedTags,
    PersonalizedRequest,
    RecommendedProduct,
    RecommendationDebugInfo,
    RecommendationResult,
)


def test_personalized_request_defaults():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="预算200送女朋友")]
    )

    assert req.current_query is None
    assert req.user_id is None
    assert req.scene == "chat"
    assert req.limit == 5
    assert req.category is None
    assert req.price_min is None
    assert req.price_max is None


def test_recommendation_result_serializes_contract_fields():
    result = RecommendationResult(
        strategy="semantic",
        reason="根据你的预算和送礼场景推荐。",
        need_tags=NeedTags(gift_for="女朋友", budget_min=150, budget_max=250),
        products=[
            RecommendedProduct(
                product_id=101,
                name="香薰蜡烛礼盒",
                category="礼品",
                price=188,
                description="小众香型，适合纪念日赠礼",
                tags=["送女友", "精致"],
                image_url="https://example.com/101.png",
                score=0.92,
                reason="预算合适，风格精致。",
            )
        ],
        debug_info=RecommendationDebugInfo(
            fallback=False,
            retrieval_count=10,
            filtered_count=1,
            route_reason="semantic需求明确",
        ),
    )

    payload = result.model_dump()

    assert payload["strategy"] == "semantic"
    assert payload["need_tags"]["gift_for"] == "女朋友"
    assert payload["products"][0]["product_id"] == 101
    assert payload["debug_info"]["fallback"] is False
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_schemas.py -v
```

预期：失败，错误包含 `ModuleNotFoundError: No module named 'app.schemas.recommend'`.

- [ ] **步骤 3：创建 Schema 模块**

创建 `backend/app/schemas/recommend.py`:

```python
"""推荐模块请求与响应契约。"""
from typing import Literal

from pydantic import BaseModel, Field

RecommendationStrategy = Literal["semantic", "popular", "collaborative"]


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class NeedTags(BaseModel):
    budget_min: float | None = None
    budget_max: float | None = None
    gender_target: str | None = None
    age_group: str | None = None
    style: str | None = None
    scenario: str | None = None
    category_intent: str | None = None
    gift_for: str | None = None
    must_have: list[str] = Field(default_factory=list)
    avoid: list[str] = Field(default_factory=list)

    def has_clear_need(self) -> bool:
        return any(
            [
                self.budget_min is not None,
                self.budget_max is not None,
                self.style,
                self.scenario,
                self.category_intent,
                self.gift_for,
                self.must_have,
            ]
        )


class PersonalizedRequest(BaseModel):
    conversation_history: list[ChatMessage]
    current_query: str | None = None
    user_id: str | None = None
    scene: str = "chat"
    limit: int = Field(default=5, ge=1, le=20)
    category: str | None = None
    price_min: float | None = Field(default=None, ge=0)
    price_max: float | None = Field(default=None, ge=0)


class RecommendedProduct(BaseModel):
    product_id: int
    name: str
    category: str
    price: float
    description: str
    tags: list[str] = Field(default_factory=list)
    image_url: str | None = None
    score: float = 0
    reason: str = ""


class RecommendationDebugInfo(BaseModel):
    fallback: bool = False
    retrieval_count: int = 0
    filtered_count: int = 0
    route_reason: str = ""


class RecommendationResult(BaseModel):
    strategy: RecommendationStrategy
    reason: str
    need_tags: NeedTags = Field(default_factory=NeedTags)
    products: list[RecommendedProduct] = Field(default_factory=list)
    debug_info: RecommendationDebugInfo = Field(default_factory=RecommendationDebugInfo)
```

- [ ] **步骤 4：运行 Schema 测试**

运行：

```bash
cd backend && pytest tests/recommend/test_schemas.py -v
```

预期：通过， 2 tests.

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/schemas/recommend.py backend/tests/recommend/test_schemas.py
git commit -m "feat: 新增推荐模块 Schema 契约"
```

预期：提交成功；提交内容只包含推荐 Schema 和对应测试。

---

## 任务 2：Mock 商品目录

**文件：**
- 新建： `backend/app/services/recommend/mock_catalog.py`
- 测试： `backend/tests/recommend/test_mock_catalog.py`

- [ ] **步骤 1：编写失败的商品目录测试**

创建 `backend/tests/recommend/test_mock_catalog.py`:

```python
from app.services.recommend.mock_catalog import MOCK_PRODUCTS, find_product, list_products


def test_mock_catalog_has_enterprise_业务验证_coverage():
    categories = {item["category"] for item in MOCK_PRODUCTS}

    assert len(MOCK_PRODUCTS) >= 24
    assert {"礼品", "3C数码", "家居百货", "食品零食"}.issubset(categories)


def test_list_products_can_filter_by_category_and_limit():
    products = list_products(category="礼品", limit=3)

    assert len(products) == 3
    assert all(product.category == "礼品" for product in products)


def test_find_product_returns_normalized_product():
    product = find_product(101)

    assert product is not None
    assert product.product_id == 101
    assert product.name
    assert product.tags
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_mock_catalog.py -v
```

预期：失败，错误包含 `ModuleNotFoundError: No module named 'app.services.recommend.mock_catalog'`.

- [ ] **步骤 3：创建 Mock 商品目录**

创建 `backend/app/services/recommend/mock_catalog.py`:

```python
"""Mock 商品池。

用于没有真实商品标签和评分数据时跑通推荐闭环。后续接模块 3 商品表时，
保持输出 RecommendedProduct 结构不变。
"""
from app.schemas.recommend import RecommendedProduct

MOCK_PRODUCTS: list[dict] = [
    {
        "product_id": 101,
        "name": "香薰蜡烛礼盒",
        "category": "礼品",
        "price": 188,
        "description": "小众香型，适合纪念日和生日送礼。",
        "tags": ["送女友", "精致", "治愈", "生日", "纪念日", "100-200"],
        "image_url": "https://example.com/products/101.png",
        "sales_count": 920,
        "rating": 4.9,
    },
    {
        "product_id": 102,
        "name": "星黛露毛绒公仔",
        "category": "礼品",
        "price": 159,
        "description": "高颜值毛绒公仔，适合女生和情侣送礼。",
        "tags": ["送女友", "高颜值", "治愈", "情侣", "生日", "100-200"],
        "image_url": "https://example.com/products/102.png",
        "sales_count": 1180,
        "rating": 4.8,
    },
    {
        "product_id": 103,
        "name": "定制刻字手链",
        "category": "礼品",
        "price": 129,
        "description": "支持刻字，适合纪念日表达心意。",
        "tags": ["送女友", "精致", "小众", "纪念日", "100-200"],
        "image_url": "https://example.com/products/103.png",
        "sales_count": 740,
        "rating": 4.7,
    },
    {
        "product_id": 104,
        "name": "男士真皮卡包",
        "category": "礼品",
        "price": 199,
        "description": "简洁耐用，适合送男友或父亲。",
        "tags": ["送男友", "长辈", "实用", "通勤", "100-200"],
        "image_url": "https://example.com/products/104.png",
        "sales_count": 610,
        "rating": 4.6,
    },
    {
        "product_id": 105,
        "name": "茶具礼盒套装",
        "category": "礼品",
        "price": 268,
        "description": "适合长辈和商务场景的实用礼盒。",
        "tags": ["长辈", "实用", "商务", "节日送礼", "200-500"],
        "image_url": "https://example.com/products/105.png",
        "sales_count": 530,
        "rating": 4.8,
    },
    {
        "product_id": 201,
        "name": "透明防摔手机壳",
        "category": "3C数码",
        "price": 39,
        "description": "四角防摔，适合日常通勤使用。",
        "tags": ["手机配件", "实用", "平价", "通勤", "百元内"],
        "image_url": "https://example.com/products/201.png",
        "sales_count": 2450,
        "rating": 4.7,
    },
    {
        "product_id": 202,
        "name": "无线蓝牙耳机",
        "category": "3C数码",
        "price": 199,
        "description": "低延迟，适合通勤、学习和运动。",
        "tags": ["数码", "学生党", "通勤", "实用", "100-200"],
        "image_url": "https://example.com/products/202.png",
        "sales_count": 1320,
        "rating": 4.6,
    },
    {
        "product_id": 203,
        "name": "桌面无线充电支架",
        "category": "3C数码",
        "price": 89,
        "description": "适合办公桌和宿舍桌面整理。",
        "tags": ["桌面", "宿舍", "实用", "收纳", "百元内"],
        "image_url": "https://example.com/products/203.png",
        "sales_count": 840,
        "rating": 4.5,
    },
    {
        "product_id": 204,
        "name": "机械键盘入门款",
        "category": "3C数码",
        "price": 239,
        "description": "适合学生党和办公人群的高性价比键盘。",
        "tags": ["学生党", "办公", "高颜值", "实用", "200-500"],
        "image_url": "https://example.com/products/204.png",
        "sales_count": 680,
        "rating": 4.6,
    },
    {
        "product_id": 301,
        "name": "桌面收纳盒三件套",
        "category": "家居百货",
        "price": 49,
        "description": "适合宿舍和办公桌收纳。",
        "tags": ["收纳", "宿舍", "学生党", "实用", "百元内"],
        "image_url": "https://example.com/products/301.png",
        "sales_count": 1560,
        "rating": 4.8,
    },
    {
        "product_id": 302,
        "name": "迷你加湿器",
        "category": "家居百货",
        "price": 69,
        "description": "小巧安静，适合宿舍和办公桌。",
        "tags": ["宿舍", "办公", "治愈", "实用", "百元内"],
        "image_url": "https://example.com/products/302.png",
        "sales_count": 1210,
        "rating": 4.7,
    },
    {
        "product_id": 303,
        "name": "高颜值床头小夜灯",
        "category": "家居百货",
        "price": 79,
        "description": "柔和灯光，适合卧室和宿舍氛围布置。",
        "tags": ["高颜值", "治愈", "宿舍", "居家", "百元内"],
        "image_url": "https://example.com/products/303.png",
        "sales_count": 980,
        "rating": 4.8,
    },
    {
        "product_id": 304,
        "name": "便携电热饭盒",
        "category": "家居百货",
        "price": 169,
        "description": "适合上班族和学生带饭。",
        "tags": ["实用", "学生党", "白领", "通勤", "100-200"],
        "image_url": "https://example.com/products/304.png",
        "sales_count": 730,
        "rating": 4.5,
    },
    {
        "product_id": 401,
        "name": "每日坚果礼盒",
        "category": "食品零食",
        "price": 99,
        "description": "独立包装，适合办公室和家庭分享。",
        "tags": ["零食", "健康", "实用", "办公室", "百元内"],
        "image_url": "https://example.com/products/401.png",
        "sales_count": 2100,
        "rating": 4.7,
    },
    {
        "product_id": 402,
        "name": "进口曲奇饼干礼盒",
        "category": "食品零食",
        "price": 128,
        "description": "包装精致，适合节日送礼。",
        "tags": ["零食", "送礼", "精致", "节日送礼", "100-200"],
        "image_url": "https://example.com/products/402.png",
        "sales_count": 870,
        "rating": 4.6,
    },
    {
        "product_id": 403,
        "name": "宿舍夜宵零食箱",
        "category": "食品零食",
        "price": 59,
        "description": "多口味组合，适合学生宿舍囤货。",
        "tags": ["学生党", "宿舍", "零食", "平价", "百元内"],
        "image_url": "https://example.com/products/403.png",
        "sales_count": 1680,
        "rating": 4.5,
    },
    {
        "product_id": 501,
        "name": "氨基酸洁面乳",
        "category": "美妆护肤",
        "price": 89,
        "description": "温和清洁，适合日常护肤入门。",
        "tags": ["女生", "护肤", "实用", "平价", "百元内"],
        "image_url": "https://example.com/products/501.png",
        "sales_count": 1470,
        "rating": 4.7,
    },
    {
        "product_id": 502,
        "name": "口红热门色号套装",
        "category": "美妆护肤",
        "price": 219,
        "description": "热门色号组合，适合送礼。",
        "tags": ["送女友", "女生", "精致", "高颜值", "200-500"],
        "image_url": "https://example.com/products/502.png",
        "sales_count": 990,
        "rating": 4.8,
    },
    {
        "product_id": 503,
        "name": "护手霜礼盒",
        "category": "美妆护肤",
        "price": 139,
        "description": "多香型组合，适合秋冬送礼。",
        "tags": ["送女友", "女生", "精致", "治愈", "100-200"],
        "image_url": "https://example.com/products/503.png",
        "sales_count": 760,
        "rating": 4.7,
    },
    {
        "product_id": 601,
        "name": "羊绒围巾",
        "category": "服饰配件",
        "price": 299,
        "description": "柔软保暖，适合送长辈或伴侣。",
        "tags": ["长辈", "送女友", "实用", "节日送礼", "200-500"],
        "image_url": "https://example.com/products/601.png",
        "sales_count": 620,
        "rating": 4.8,
    },
    {
        "product_id": 602,
        "name": "棒球帽基础款",
        "category": "服饰配件",
        "price": 79,
        "description": "百搭款，适合通勤和旅行。",
        "tags": ["男生", "女生", "通勤", "旅行", "百元内"],
        "image_url": "https://example.com/products/602.png",
        "sales_count": 1110,
        "rating": 4.5,
    },
    {
        "product_id": 603,
        "name": "小众设计耳饰",
        "category": "服饰配件",
        "price": 119,
        "description": "轻巧精致，适合日常搭配和送礼。",
        "tags": ["送女友", "女生", "精致", "小众", "100-200"],
        "image_url": "https://example.com/products/603.png",
        "sales_count": 820,
        "rating": 4.7,
    },
    {
        "product_id": 701,
        "name": "旅行洗漱收纳包",
        "category": "旅行用品",
        "price": 45,
        "description": "防水分区，适合短途旅行。",
        "tags": ["旅行", "收纳", "实用", "平价", "百元内"],
        "image_url": "https://example.com/products/701.png",
        "sales_count": 930,
        "rating": 4.6,
    },
    {
        "product_id": 702,
        "name": "便携颈枕",
        "category": "旅行用品",
        "price": 89,
        "description": "适合长途出行和午休。",
        "tags": ["旅行", "实用", "白领", "治愈", "百元内"],
        "image_url": "https://example.com/products/702.png",
        "sales_count": 680,
        "rating": 4.5,
    },
]


def _to_product(item: dict, score: float = 0, reason: str = "") -> RecommendedProduct:
    return RecommendedProduct(
        product_id=item["product_id"],
        name=item["name"],
        category=item["category"],
        price=float(item["price"]),
        description=item["description"],
        tags=list(item["tags"]),
        image_url=item.get("image_url"),
        score=score,
        reason=reason,
    )


def list_products(category: str | None = None, limit: int | None = None) -> list[RecommendedProduct]:
    items = MOCK_PRODUCTS
    if category:
        items = [item for item in items if item["category"] == category]
    products = [_to_product(item) for item in items]
    if limit is not None:
        return products[:limit]
    return products


def find_product(product_id: int) -> RecommendedProduct | None:
    for item in MOCK_PRODUCTS:
        if item["product_id"] == product_id:
            return _to_product(item)
    return None


def product_metric(product_id: int, key: str, default: float = 0) -> float:
    for item in MOCK_PRODUCTS:
        if item["product_id"] == product_id:
            return float(item.get(key, default))
    return default
```

- [ ] **步骤 4：运行商品目录测试**

运行：

```bash
cd backend && pytest tests/recommend/test_mock_catalog.py -v
```

预期：通过， 3 tests.

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/services/recommend/mock_catalog.py backend/tests/recommend/test_mock_catalog.py
git commit -m "feat: 新增推荐模块 Mock 商品目录"
```

预期：提交成功；提交内容只包含 Mock 商品目录和对应测试。

---

## 任务 3：评分工具函数

**文件：**
- 新建： `backend/app/services/recommend/scoring.py`
- 测试： `backend/tests/recommend/test_scoring.py`

- [ ] **步骤 1：编写失败的评分测试**

创建 `backend/tests/recommend/test_scoring.py`:

```python
from app.schemas.recommend import NeedTags, RecommendedProduct
from app.services.recommend.scoring import budget_matches, rank_by_tags, tag_overlap_score


def make_product(product_id: int, price: float, tags: list[str]) -> RecommendedProduct:
    return RecommendedProduct(
        product_id=product_id,
        name=f"商品{product_id}",
        category="礼品",
        price=price,
        description="测试商品",
        tags=tags,
    )


def test_budget_matches_open_and_closed_ranges():
    product = make_product(1, 188, ["送女友"])

    assert budget_matches(product, NeedTags(budget_min=150, budget_max=250)) is True
    assert budget_matches(product, NeedTags(budget_max=100)) is False
    assert budget_matches(product, NeedTags()) is True


def test_tag_overlap_score_uses_need_tags():
    product = make_product(1, 188, ["送女友", "精致", "生日"])
    needs = NeedTags(gift_for="女朋友", style="精致", scenario="生日", must_have=["高颜值"])

    assert tag_overlap_score(product, needs) >= 2


def test_rank_by_tags_filters_budget_and_sorts_score():
    products = [
        make_product(1, 300, ["送女友", "精致"]),
        make_product(2, 188, ["送女友", "精致", "生日"]),
        make_product(3, 59, ["学生党", "宿舍"]),
    ]
    needs = NeedTags(gift_for="女朋友", style="精致", scenario="生日", budget_max=250)

    ranked = rank_by_tags(products, needs, limit=2)

    assert [item.product_id for item in ranked] == [2, 3]
    assert ranked[0].score > ranked[1].score
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_scoring.py -v
```

预期：失败，错误包含 `ModuleNotFoundError: No module named 'app.services.recommend.scoring'`.

- [ ] **步骤 3：创建评分工具函数**

创建 `backend/app/services/recommend/scoring.py`:

```python
"""推荐排序与过滤工具函数。"""
from app.schemas.recommend import NeedTags, RecommendedProduct

GIFT_FOR_ALIASES = {
    "女朋友": ["送女友", "女生", "情侣"],
    "男朋友": ["送男友", "男生", "情侣"],
    "爸爸": ["长辈", "实用"],
    "妈妈": ["长辈", "实用"],
    "长辈": ["长辈", "实用"],
}


def budget_matches(product: RecommendedProduct, needs: NeedTags) -> bool:
    if needs.budget_min is not None and product.price < needs.budget_min:
        return False
    if needs.budget_max is not None and product.price > needs.budget_max:
        return False
    return True


def need_keywords(needs: NeedTags) -> set[str]:
    words: set[str] = set()
    for value in [needs.style, needs.scenario, needs.category_intent, needs.gender_target, needs.age_group]:
        if value:
            words.add(value)
    if needs.gift_for:
        words.add(needs.gift_for)
        words.update(GIFT_FOR_ALIASES.get(needs.gift_for, []))
    words.update(needs.must_have)
    return {word for word in words if word}


def tag_overlap_score(product: RecommendedProduct, needs: NeedTags) -> float:
    keywords = need_keywords(needs)
    if not keywords:
        return 0
    tag_set = set(product.tags)
    text = f"{product.name} {product.category} {product.description} {' '.join(product.tags)}"
    exact_hits = len(keywords & tag_set)
    text_hits = sum(1 for word in keywords if word in text and word not in tag_set)
    return float(exact_hits * 2 + text_hits)


def rank_by_tags(
    products: list[RecommendedProduct],
    needs: NeedTags,
    limit: int,
) -> list[RecommendedProduct]:
    scored: list[RecommendedProduct] = []
    for product in products:
        if not budget_matches(product, needs):
            continue
        score = tag_overlap_score(product, needs)
        scored.append(product.model_copy(update={"score": score}))
    scored.sort(key=lambda item: (item.score, -item.price), reverse=True)
    return scored[:limit]
```

- [ ] **步骤 4：运行评分测试**

运行：

```bash
cd backend && pytest tests/recommend/test_scoring.py -v
```

预期：通过， 3 tests.

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/services/recommend/scoring.py backend/tests/recommend/test_scoring.py
git commit -m "feat: 新增推荐评分与过滤工具"
```

预期：提交成功；提交内容只包含评分工具和对应测试。

---

## 任务 4：热门推荐器

**文件：**
- 修改： `backend/app/services/recommend/hot_recommender.py`
- 测试： `backend/tests/recommend/test_hot_recommender.py`

- [ ] **步骤 1：编写失败的热门推荐测试**

创建 `backend/tests/recommend/test_hot_recommender.py`:

```python
import pytest

from app.services.recommend.hot_recommender import top_n


@pytest.mark.asyncio
async def test_top_n_returns_products_sorted_by_hotness():
    products = await top_n(db=None, category="", limit=3)

    assert len(products) == 3
    assert products[0].score >= products[1].score >= products[2].score
    assert products[0].reason


@pytest.mark.asyncio
async def test_top_n_filters_category():
    products = await top_n(db=None, category="礼品", limit=5)

    assert len(products) == 5
    assert all(product.category == "礼品" for product in products)
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_hot_recommender.py -v
```

预期：失败，错误包含 `NotImplementedError`，来源于 `hot_recommender.top_n`。

- [ ] **步骤 3：基于 Mock 商品目录实现热门推荐器**

替换 `backend/app/services/recommend/hot_recommender.py` 为：

```python
"""L1 热门推荐。"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.recommend import RecommendedProduct
from app.services.recommend.mock_catalog import MOCK_PRODUCTS, product_metric


def _hot_score(product_id: int) -> float:
    sales_count = product_metric(product_id, "sales_count")
    rating = product_metric(product_id, "rating")
    return round(sales_count / 1000 + rating, 4)


async def top_n(
    db: AsyncSession | None,
    category: str = "",
    limit: int = 10,
) -> list[RecommendedProduct]:
    """按热度返回商品。

    当前阶段使用 Mock 商品池。保留 db 参数，使后续可切换为 PostgreSQL 查询而不改 API。
    """
    items = MOCK_PRODUCTS
    if category:
        items = [item for item in items if item["category"] == category]

    products = [
        RecommendedProduct(
            product_id=item["product_id"],
            name=item["name"],
            category=item["category"],
            price=float(item["price"]),
            description=item["description"],
            tags=list(item["tags"]),
            image_url=item.get("image_url"),
            score=_hot_score(item["product_id"]),
            reason=f"近期销量 {item['sales_count']}，评分 {item['rating']}，适合作为热门推荐。",
        )
        for item in items
    ]
    products.sort(key=lambda product: product.score, reverse=True)
    return products[:limit]
```

- [ ] **步骤 4：运行热门推荐测试**

运行：

```bash
cd backend && pytest tests/recommend/test_hot_recommender.py -v
```

预期：通过， 2 tests.

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/services/recommend/hot_recommender.py backend/tests/recommend/test_hot_recommender.py
git commit -m "feat: 实现热门商品推荐能力"
```

预期：提交成功；提交内容只包含热门推荐器和对应测试。

---

## 任务 5：规则优先的需求提取

**文件：**
- 修改： `backend/app/services/recommend/llm_recommender.py`
- 测试： `backend/tests/recommend/test_need_extraction.py`

- [ ] **步骤 1：编写失败的需求提取测试**

创建 `backend/tests/recommend/test_need_extraction.py`:

```python
import pytest

from app.schemas.recommend import ChatMessage
from app.services.recommend.llm_recommender import extract_needs


@pytest.mark.asyncio
async def test_extract_needs_for_gift_budget_and_style():
    needs = await extract_needs(
        [ChatMessage(role="user", content="有没有适合送女朋友的礼物，预算200左右，精致一点")]
    )

    assert needs.gift_for == "女朋友"
    assert needs.budget_min == 150
    assert needs.budget_max == 250
    assert needs.style == "精致"
    assert needs.scenario == "送礼"
    assert needs.category_intent == "礼品"


@pytest.mark.asyncio
async def test_extract_needs_for_student_dorm_low_budget():
    needs = await extract_needs(
        [ChatMessage(role="user", content="推荐一些学生党宿舍好物，最好100以内")]
    )

    assert needs.age_group == "学生党"
    assert needs.scenario == "宿舍"
    assert needs.budget_max == 100
    assert "平价" in needs.must_have
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_need_extraction.py -v
```

预期：失败，错误包含 `NotImplementedError`，来源于 `extract_needs`。

- [ ] **步骤 3：实现规则优先提取，并保留语义推荐器桩函数**

> **字段说明：** `NeedTags` 中的 `gender_target` 和 `avoid` 在本规则提取阶段不赋值，保持默认（`None` / 空列表）。这是有意保留的扩展字段——设计文档 6.7 约定它们作为与模块 5 共享的结构化语义槽位，后续 LLM 提取阶段（见"升级到 LLM 需求提取的接缝"）补齐。不要因为规则层没填它们就删除字段。

替换 `backend/app/services/recommend/llm_recommender.py` 为：

```python
"""L2 会话理解推荐。

当前迭代采用规则优先的需求提取和 Mock 商品检索，避免 LLM 未接入时阻塞业务验证。
"""
import re

from app.schemas.recommend import ChatMessage, NeedTags, RecommendationResult


def _conversation_text(conversation_history: list[ChatMessage | dict]) -> str:
    contents: list[str] = []
    for message in conversation_history:
        if isinstance(message, dict):
            content = str(message.get("content", ""))
        else:
            content = message.content
        if content:
            contents.append(content)
    return "\n".join(contents)


def _extract_budget(text: str) -> tuple[float | None, float | None]:
    range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-到至~]\s*(\d+(?:\.\d+)?)", text)
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        return min(low, high), max(low, high)

    number_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块|预算)?\s*(左右|以内|以下|以上)?", text)
    if not number_match:
        return None, None

    value = float(number_match.group(1))
    qualifier = number_match.group(2) or ""
    if qualifier in {"以内", "以下"}:
        return None, value
    if qualifier == "以上":
        return value, None
    spread = max(50, value * 0.25)
    return max(0, value - spread), value + spread


async def extract_needs(conversation_history: list[ChatMessage | dict]) -> NeedTags:
    """从会话中提取推荐需求标签。"""
    text = _conversation_text(conversation_history)
    budget_min, budget_max = _extract_budget(text)

    gift_for = None
    if "女朋友" in text or "女友" in text:
        gift_for = "女朋友"
    elif "男朋友" in text or "男友" in text:
        gift_for = "男朋友"
    elif "爸爸" in text or "父亲" in text:
        gift_for = "爸爸"
    elif "妈妈" in text or "母亲" in text:
        gift_for = "妈妈"
    elif "长辈" in text:
        gift_for = "长辈"

    scenario = None
    if any(word in text for word in ["送", "礼物", "生日", "纪念日", "节日"]):
        scenario = "送礼"
    if "宿舍" in text:
        scenario = "宿舍"
    elif "通勤" in text:
        scenario = "通勤"
    elif "旅行" in text:
        scenario = "旅行"

    style = None
    for word in ["精致", "实用", "高颜值", "小众", "治愈", "平价"]:
        if word in text:
            style = word
            break

    age_group = "学生党" if "学生" in text or "学生党" in text else None

    category_intent = None
    if any(word in text for word in ["礼物", "送", "生日", "纪念日"]):
        category_intent = "礼品"
    elif any(word in text for word in ["手机壳", "耳机", "键盘", "数码"]):
        category_intent = "3C数码"
    elif any(word in text for word in ["零食", "饼干", "夜宵"]):
        category_intent = "食品零食"
    elif any(word in text for word in ["护肤", "口红", "洁面"]):
        category_intent = "美妆护肤"

    must_have: list[str] = []
    if "100以内" in text or "便宜" in text or "平价" in text:
        must_have.append("平价")
    if "高颜值" in text:
        must_have.append("高颜值")
    if "好物" in text:
        must_have.append("实用")

    return NeedTags(
        budget_min=budget_min,
        budget_max=budget_max,
        age_group=age_group,
        style=style,
        scenario=scenario,
        category_intent=category_intent,
        gift_for=gift_for,
        must_have=must_have,
    )


async def recommend(conversation_history: list[ChatMessage | dict], limit: int = 5) -> RecommendationResult:
    """语义推荐主入口。Task 6 会补齐完整链路。"""
    needs = await extract_needs(conversation_history)
    return RecommendationResult(
        strategy="semantic",
        reason="已提取用户需求，语义推荐链路将在下一任务返回商品。",
        need_tags=needs,
        products=[],
    )
```

- [ ] **步骤 4：运行需求提取测试**

运行：

```bash
cd backend && pytest tests/recommend/test_need_extraction.py -v
```

预期：通过， 2 tests.

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/services/recommend/llm_recommender.py backend/tests/recommend/test_need_extraction.py
git commit -m "feat: 实现推荐需求规则提取"
```

预期：提交成功；提交内容只包含需求提取实现和对应测试。

---

## 任务 6：语义推荐链路

**文件：**
- 修改： `backend/app/services/recommend/llm_recommender.py`
- 测试： `backend/tests/recommend/test_semantic_recommender.py`

- [ ] **步骤 1：编写失败的语义推荐测试**

创建 `backend/tests/recommend/test_semantic_recommender.py`:

```python
import pytest

from app.schemas.recommend import ChatMessage
from app.services.recommend.llm_recommender import recommend


@pytest.mark.asyncio
async def test_semantic_recommendation_returns_gift_products_with_reasons():
    result = await recommend(
        [ChatMessage(role="user", content="有没有适合送女朋友的礼物，预算200左右，精致一点")],
        limit=3,
    )

    assert result.strategy == "semantic"
    assert result.need_tags.gift_for == "女朋友"
    assert len(result.products) == 3
    assert all(product.reason for product in result.products)
    assert result.products[0].score > 0


@pytest.mark.asyncio
async def test_semantic_recommendation_respects_budget():
    result = await recommend(
        [ChatMessage(role="user", content="推荐一些学生党宿舍好物，最好100以内")],
        limit=5,
    )

    assert result.products
    assert all(product.price <= 100 for product in result.products)
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_semantic_recommender.py -v
```

预期：失败，因为 `recommend()` 当前返回空的 `products` 列表。

- [ ] **步骤 3：用商品排序逻辑替换语义推荐函数**

只编辑 `backend/app/services/recommend/llm_recommender.py` 底部的 `recommend()` 函数：

```python
from app.services.recommend.mock_catalog import list_products
from app.services.recommend.scoring import rank_by_tags
```

然后将现有 `recommend()` 函数替换为：

```python
async def recommend(conversation_history: list[ChatMessage | dict], limit: int = 5) -> RecommendationResult:
    """基于会话需求标签返回语义推荐结果。"""
    needs = await extract_needs(conversation_history)
    products = list_products(category=needs.category_intent)
    if not products:
        products = list_products()

    ranked = rank_by_tags(products, needs, limit=limit)
    reason = "根据你的需求，我优先匹配了预算、场景、对象和风格都更接近的商品。"
    if needs.gift_for and needs.budget_max:
        reason = f"根据你给出的预算和送{needs.gift_for}的场景，我优先推荐匹配度更高的商品。"
    elif needs.scenario:
        reason = f"根据你提到的{needs.scenario}场景，我优先推荐更贴合使用场景的商品。"

    products_with_reasons = []
    for product in ranked:
        reason_parts = []
        if needs.budget_max is not None and product.price <= needs.budget_max:
            reason_parts.append("价格符合预算")
        if needs.style and needs.style in " ".join(product.tags):
            reason_parts.append(f"风格偏{needs.style}")
        if needs.scenario and needs.scenario in " ".join(product.tags):
            reason_parts.append(f"适合{needs.scenario}场景")
        if needs.gift_for and any(tag in product.tags for tag in ["送女友", "送男友", "长辈"]):
            reason_parts.append("送礼属性明确")
        product_reason = "，".join(reason_parts) or "与当前需求标签匹配度较高"
        products_with_reasons.append(product.model_copy(update={"reason": product_reason}))

    return RecommendationResult(
        strategy="semantic",
        reason=reason,
        need_tags=needs,
        products=products_with_reasons,
        debug_info={
            "fallback": False,
            "retrieval_count": len(products),
            "filtered_count": len(products_with_reasons),
            "route_reason": "用户需求可结构化，使用语义推荐",
        },
    )
```

- [ ] **步骤 4：运行语义推荐测试**

运行：

```bash
cd backend && pytest tests/recommend/test_semantic_recommender.py -v
```

预期：通过， 2 tests.

- [ ] **步骤 5：运行目前所有推荐单元测试**

运行：

```bash
cd backend && pytest tests/recommend/test_schemas.py tests/recommend/test_mock_catalog.py tests/recommend/test_scoring.py tests/recommend/test_hot_recommender.py tests/recommend/test_need_extraction.py tests/recommend/test_semantic_recommender.py -v
```

预期：所选测试全部通过。

- [ ] **步骤 6：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/services/recommend/llm_recommender.py backend/tests/recommend/test_semantic_recommender.py
git commit -m "feat: 实现会话语义商品推荐链路"
```

预期：提交成功；提交内容只包含语义推荐链路实现和对应测试。

---

## 任务 7：协同/关联推荐器

**文件：**
- 修改： `backend/app/services/recommend/collaborative.py`
- 测试： `backend/tests/recommend/test_collaborative.py`

- [ ] **步骤 1：编写失败的关联推荐测试**

创建 `backend/tests/recommend/test_collaborative.py`:

```python
import pytest

from app.services.recommend.collaborative import related


@pytest.mark.asyncio
async def test_related_returns_same_category_or_tag_overlap_products():
    products = await related(db=None, product_id=101, limit=3)

    assert len(products) == 3
    assert all(product.product_id != 101 for product in products)
    assert products[0].score >= products[1].score
    assert products[0].reason


@pytest.mark.asyncio
async def test_related_unknown_product_returns_empty_list():
    products = await related(db=None, product_id=999999, limit=3)

    assert products == []
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_collaborative.py -v
```

预期：失败，错误包含 `NotImplementedError`，来源于 `collaborative.related`。

- [ ] **步骤 3：实现关联推荐**

替换 `backend/app/services/recommend/collaborative.py` 为：

```python
"""L3 关联推荐。"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.recommend import RecommendedProduct
from app.services.recommend.mock_catalog import find_product, list_products

MOCK_COPURCHASES: dict[int, list[int]] = {
    101: [103, 503, 603, 102],
    102: [101, 103, 502, 603],
    201: [203, 202, 204],
    301: [302, 303, 701],
    401: [402, 403],
}


def _related_score(base: RecommendedProduct, candidate: RecommendedProduct) -> float:
    score = 0.0
    if candidate.category == base.category:
        score += 3
    score += len(set(base.tags) & set(candidate.tags)) * 1.5
    if candidate.product_id in MOCK_COPURCHASES.get(base.product_id, []):
        score += 4
    return round(score, 4)


async def related(
    db: AsyncSession | None,
    product_id: int,
    limit: int = 5,
) -> list[RecommendedProduct]:
    """返回与目标商品相关的商品。"""
    base = find_product(product_id)
    if base is None:
        return []

    candidates = [product for product in list_products() if product.product_id != product_id]
    scored = []
    for candidate in candidates:
        score = _related_score(base, candidate)
        if score <= 0:
            continue
        reason = "与当前商品类目或标签相近"
        if candidate.product_id in MOCK_COPURCHASES.get(product_id, []):
            reason = "Mock 共购关系较强，适合作为搭配或相似推荐"
        scored.append(candidate.model_copy(update={"score": score, "reason": reason}))

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:limit]
```

- [ ] **步骤 4：运行关联推荐测试**

运行：

```bash
cd backend && pytest tests/recommend/test_collaborative.py -v
```

预期：通过， 2 tests.

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/services/recommend/collaborative.py backend/tests/recommend/test_collaborative.py
git commit -m "feat: 实现关联商品推荐能力"
```

预期：提交成功；提交内容只包含关联推荐器和对应测试。

---

## 任务 8：策略路由与兜底

**文件：**
- 修改： `backend/app/services/recommend/strategies.py`
- 测试： `backend/tests/recommend/test_strategies.py`

- [ ] **步骤 1：编写失败的策略测试**

创建 `backend/tests/recommend/test_strategies.py`:

```python
import pytest

from app.schemas.recommend import ChatMessage, PersonalizedRequest
from app.services.recommend.strategies import recommend


@pytest.mark.asyncio
async def test_strategy_routes_clear_need_to_semantic():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="送女朋友礼物，预算200左右，精致一点")]
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "semantic"
    assert result.products
    assert result.need_tags.gift_for == "女朋友"


@pytest.mark.asyncio
async def test_strategy_routes_hot_request_to_popular():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐几个热门商品")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "popular"
    assert len(result.products) == 3


@pytest.mark.asyncio
async def test_strategy_routes_related_query_to_collaborative():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="这个101有没有类似款")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "collaborative"
    assert len(result.products) == 3
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_strategies.py -v
```

预期：失败，因为 `recommend()` 不接受 `req` 参数，或仍然抛出 `NotImplementedError`。

- [ ] **步骤 3：实现策略路由**

替换 `backend/app/services/recommend/strategies.py` 为：

```python
"""推荐策略调度。"""
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.recommend import PersonalizedRequest, RecommendationResult
from app.services.recommend import collaborative, hot_recommender, llm_recommender


def _history_text(req: PersonalizedRequest) -> str:
    parts = [message.content for message in req.conversation_history]
    if req.current_query:
        parts.append(req.current_query)
    return "\n".join(parts)


def _extract_product_id(text: str) -> int | None:
    match = re.search(r"(?:商品|product_id|id)?\s*#?(\d{3,})", text, re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1))


def _asks_for_related(text: str) -> bool:
    return any(word in text for word in ["类似", "相关", "搭配", "同款", "买了这个", "这个"])


def _asks_for_hot(text: str) -> bool:
    return any(word in text for word in ["热门", "销量", "爆款", "排行榜"])


def _has_semantic_need(text: str) -> bool:
    return any(
        word in text
        for word in ["推荐", "送", "礼物", "预算", "适合", "宿舍", "通勤", "旅行", "高颜值", "精致", "实用"]
    )


async def recommend(
    req: PersonalizedRequest,
    db: AsyncSession | None = None,
) -> RecommendationResult:
    """根据上下文选择推荐策略并返回统一推荐结果。"""
    text = _history_text(req)

    if _asks_for_related(text):
        product_id = _extract_product_id(text)
        if product_id is not None:
            products = await collaborative.related(db=db, product_id=product_id, limit=req.limit)
            if products:
                return RecommendationResult(
                    strategy="collaborative",
                    reason="根据你提到的商品，为你推荐相似或可搭配的商品。",
                    products=products,
                    debug_info={
                        "fallback": False,
                        "retrieval_count": len(products),
                        "filtered_count": len(products),
                        "route_reason": "识别到类似款或搭配款需求",
                    },
                )

    if _asks_for_hot(text) or not _has_semantic_need(text):
        products = await hot_recommender.top_n(db=db, category=req.category or "", limit=req.limit)
        return RecommendationResult(
            strategy="popular",
            reason="当前需求较宽泛，先为你推荐近期热门商品。",
            products=products,
            debug_info={
                "fallback": False,
                "retrieval_count": len(products),
                "filtered_count": len(products),
                "route_reason": "热门或冷启动推荐",
            },
        )

    semantic_result = await llm_recommender.recommend(req.conversation_history, limit=req.limit)
    if semantic_result.products:
        return semantic_result

    products = await hot_recommender.top_n(db=db, category=req.category or "", limit=req.limit)
    return RecommendationResult(
        strategy="popular",
        reason="语义推荐暂未召回结果，已为你切换到热门推荐。",
        need_tags=semantic_result.need_tags,
        products=products,
        debug_info={
            "fallback": True,
            "retrieval_count": len(products),
            "filtered_count": len(products),
            "route_reason": "语义推荐为空，回退热门推荐",
        },
    )
```

- [ ] **步骤 4：运行策略测试**

运行：

```bash
cd backend && pytest tests/recommend/test_strategies.py -v
```

预期：通过， 3 tests.

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/services/recommend/strategies.py backend/tests/recommend/test_strategies.py
git commit -m "feat: 实现推荐策略路由与兜底"
```

预期：提交成功；提交内容只包含策略路由和对应测试。

---

## 任务 9：推荐 API 接线

**文件：**
- 修改： `backend/app/api/recommend.py`
- 测试： `backend/tests/recommend/test_recommend_api.py`

- [ ] **步骤 1：编写失败的 API 测试**

创建 `backend/tests/recommend/test_recommend_api.py`:

```python
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_personalized_api_returns_semantic_result():
    resp = client.post(
        "/api/recommend/personalized",
        json={
            "conversation_history": [
                {"role": "user", "content": "有没有适合送女朋友的礼物，预算200左右，精致一点"}
            ],
            "limit": 3,
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["strategy"] == "semantic"
    assert len(body["data"]["products"]) == 3


def test_hot_api_returns_products():
    resp = client.get("/api/recommend/hot?category=礼品&limit=2")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert len(body["data"]["products"]) == 2
    assert body["data"]["products"][0]["category"] == "礼品"


def test_related_api_returns_products():
    resp = client.get("/api/recommend/related/101?limit=2")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert len(body["data"]["products"]) == 2


def test_recommend_routes_have_names_and_descriptions():
    schema = client.get("/openapi.json").json()
    personalized = schema["paths"]["/api/recommend/personalized"]["post"]
    hot = schema["paths"]["/api/recommend/hot"]["get"]
    related = schema["paths"]["/api/recommend/related/{product_id}"]["get"]

    assert personalized["summary"] == "个性化推荐"
    assert "会话上下文" in personalized["description"]
    assert hot["summary"] == "热门推荐"
    assert "冷启动" in hot["description"]
    assert related["summary"] == "关联推荐"
    assert "类似款" in related["description"]
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_recommend_api.py -v
```

预期：失败，因为当前 API 返回空的占位商品，或尚未使用新的 Schema。

> **依赖说明：** 本测试通过 `TestClient` 调用注入了 `Depends(get_db)` 的路由。Task 0 创建的 `tests/recommend/conftest.py` 已覆盖 `get_db` 为 `yield None`，因此 Mock-first 阶段无需真实 PostgreSQL 即可运行。如果本测试报数据库连接错误，先确认 Task 0 的 conftest 已存在且被加载。

- [ ] **步骤 3：将 API 接入服务层**

整体替换 `backend/app/api/recommend.py` 为下面内容。注意：这一步会删除文件顶部原有的本地 `PersonalizedRequest` 类（Task 1 过渡期说明里提到的旧类），改为从 `app.schemas.recommend` 导入统一 Schema。

```python
"""推荐接口（模块 4）。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.response import ok
from app.db.session import get_db
from app.schemas.recommend import PersonalizedRequest
from app.services.recommend import collaborative, hot_recommender, strategies

router = APIRouter()


@router.post(
    "/personalized",
    name="个性化推荐",
    summary="个性化推荐",
    description="根据会话上下文选择推荐策略并返回商品列表、推荐理由和需求标签。",
)
async def personalized(req: PersonalizedRequest, db: AsyncSession = Depends(get_db)):
    """个性化推荐。"""
    result = await strategies.recommend(req=req, db=db)
    return ok(result.model_dump())


@router.get(
    "/hot",
    name="热门推荐",
    summary="热门推荐",
    description="按热度返回商品列表，支持按类目过滤，适合冷启动和兜底场景。",
)
async def hot(category: str = "", limit: int = 10, db: AsyncSession = Depends(get_db)):
    """热门推荐。"""
    products = await hot_recommender.top_n(db=db, category=category, limit=limit)
    return ok({"products": [product.model_dump() for product in products]})


@router.get(
    "/related/{product_id}",
    name="关联推荐",
    summary="关联推荐",
    description="根据指定商品返回类似款、搭配款或 Mock 共购关系较强的商品。",
)
async def related(product_id: int, limit: int = 5, db: AsyncSession = Depends(get_db)):
    """关联推荐。"""
    products = await collaborative.related(db=db, product_id=product_id, limit=limit)
    return ok({"products": [product.model_dump() for product in products]})
```

- [ ] **步骤 4：运行 API 测试**

运行：

```bash
cd backend && pytest tests/recommend/test_recommend_api.py -v
```

预期：通过，4 tests。

- [ ] **步骤 5：提交本地 Git**

运行：

```bash
git status --short
git add backend/app/api/recommend.py backend/tests/recommend/test_recommend_api.py
git commit -m "feat: 接入推荐 API 服务层"
```

预期：提交成功；提交内容只包含推荐 API 接线和对应测试。

---

## 任务 10：商品向量化准备

> 执行记录（2026-06-23）：已完成。当前实现已从 Mock-safe 商品文本准备升级为真实商品向量链路：支持 `product_embeddings` Milvus collection 创建、从 PostgreSQL `products` 读取商品、调用 Embedding 生成向量、写入 Milvus，并保留 Mock 兜底。验证命令：`backend\.venv\Scripts\python.exe -m pytest`，结果 `131 passed, 3 warnings`。

**文件：**
- 修改： `backend/app/services/recommend/product_embedding.py`
- 测试： `backend/tests/recommend/test_product_embedding.py`

- [x] **步骤 1：编写失败的商品向量化测试**

创建 `backend/tests/recommend/test_product_embedding.py`:

```python
import pytest

from app.services.recommend.mock_catalog import find_product
from app.services.recommend.product_embedding import build_product_text, rebuild_all, sync_product


def test_build_product_text_contains_searchable_fields():
    product = find_product(101)

    text = build_product_text(product)

    assert "香薰蜡烛礼盒" in text
    assert "礼品" in text
    assert "送女友" in text
    assert "精致" in text


@pytest.mark.asyncio
async def test_sync_product_returns_false_for_unknown_product():
    synced = await sync_product(999999)

    assert synced is False


@pytest.mark.asyncio
async def test_rebuild_all_returns_mock_catalog_count():
    count = await rebuild_all()

    assert count >= 24
```

- [x] **步骤 2：运行测试并确认失败**

运行：

```bash
cd backend && pytest tests/recommend/test_product_embedding.py -v
```

预期：失败，因为 `build_product_text` 不存在，并且同步函数会抛出 `NotImplementedError`。

- [x] **步骤 3：实现 Mock 安全的向量化准备**

替换 `backend/app/services/recommend/product_embedding.py` 为：

```python
"""商品向量化准备。

当前阶段构建稳定的商品检索文本，并提供 mock-safe 的同步函数。
向量库写入可在 Milvus 接入完成后替换到 sync_product 内部。
"""
from app.schemas.recommend import RecommendedProduct
from app.services.recommend.mock_catalog import find_product, list_products


def build_product_text(product: RecommendedProduct | None) -> str:
    if product is None:
        return ""
    parts = [
        product.name,
        product.category,
        product.description,
        " ".join(product.tags),
    ]
    return " ".join(part for part in parts if part).strip()


async def sync_product(product_id: int) -> bool:
    """构建单个商品的向量化文本。

    返回 True 表示商品存在且文本可构建；返回 False 表示商品不存在。
    """
    product = find_product(product_id)
    return bool(build_product_text(product))


async def rebuild_all() -> int:
    """全量重建商品向量的 mock-safe 入口，返回可处理商品数。"""
    products = list_products()
    return sum(1 for product in products if build_product_text(product))
```

- [x] **步骤 4：运行商品向量化测试**

运行：

```bash
cd backend && pytest tests/recommend/test_product_embedding.py -v
```

预期：通过， 3 tests.

- [x] **步骤 5：运行全部推荐测试**

运行：

```bash
cd backend && pytest tests/recommend -v
```

预期：全部推荐测试通过。

- [ ] **步骤 6：提交本地 Git**

> 说明：本会话遵循 Codex 约束“除非明确要求，不主动 git commit”，因此未自动提交；可在你确认后单独提交。

运行：

```bash
git status --short
git add backend/app/services/recommend/product_embedding.py backend/tests/recommend/test_product_embedding.py
git commit -m "feat: 完成商品向量化文本准备"
```

预期：提交成功；提交内容只包含商品向量化准备和对应测试。

---

## 任务 11：Prompt 契约文档

> 执行记录（2026-06-23）：已完成。`need_extraction.md` 与 `product_recommend.md` 均可读取，且包含 JSON 契约。验证输出：`prompt docs ok`。

**文件：**
- 修改： `backend/app/services/recommend/prompts/need_extraction.md`
- 修改： `backend/app/services/recommend/prompts/product_recommend.md`

- [x] **步骤 1：更新需求提取 Prompt 契约**

替换 `backend/app/services/recommend/prompts/need_extraction.md` 为：

```markdown
# 推荐需求标签提取 Prompt

你是 SmartCS 的电商推荐需求理解器。请从用户最近的对话中提取结构化推荐需求。

## 输出 JSON 字段

```json
{
  "budget_min": 150,
  "budget_max": 250,
  "gender_target": null,
  "age_group": null,
  "style": "精致",
  "scenario": "送礼",
  "category_intent": "礼品",
  "gift_for": "女朋友",
  "must_have": ["高颜值"],
  "avoid": []
}
```

## 规则

- 只输出 JSON，不输出解释。
- 不确定的字段输出 `null` 或空数组。
- 金额范围要用数字，不要带“元”。
- 用户说“200左右”时，允许映射为 `150-250`。
- 用户说“100以内”时，输出 `budget_max = 100`。
- 用户表达送礼对象时，优先写入 `gift_for`。
- 用户表达宿舍、通勤、旅行、生日、纪念日等上下文时，写入 `scenario`。
```

- [x] **步骤 2：更新商品推荐理由 Prompt 契约**

替换 `backend/app/services/recommend/prompts/product_recommend.md` 为：

```markdown
# 商品推荐理由生成 Prompt

你是 SmartCS 的电商推荐理由生成器。请根据用户需求标签和候选商品，为推荐结果生成简洁、真实、不夸大的理由。

## 输入

- 用户需求标签：预算、送礼对象、场景、风格、类目等。
- 候选商品：商品名、类目、价格、描述、标签。

## 输出 JSON 字段

```json
{
  "overall_reason": "根据你的预算和送礼场景，我优先挑选了几款适合送女朋友的精致礼品。",
  "product_reasons": {
    "101": "价格落在预算内，礼品属性强，整体风格偏精致治愈。"
  }
}
```

## 规则

- 不能编造商品字段中不存在的信息。
- 不承诺疗效、绝对质量或真实库存。
- 每个单商品理由不超过 40 个中文字符。
- 总体理由不超过 60 个中文字符。
- 如果商品只是兜底热门推荐，要说明“先推荐热门商品”，不要伪装成深度个性化。
```

- [x] **步骤 3：验证 Prompt 文件可读取**

运行：

```bash
cd backend && python - <<'PY'
from pathlib import Path
for path in [
    Path('app/services/recommend/prompts/need_extraction.md'),
    Path('app/services/recommend/prompts/product_recommend.md'),
]:
    text = path.read_text(encoding='utf-8')
    assert 'JSON' in text
    assert len(text) > 100
print('prompt docs ok')
PY
```

预期输出包含 `prompt docs ok`.

- [ ] **步骤 4：提交本地 Git**

> 说明：本会话未自动提交；可在你确认后单独提交。

运行：

```bash
git status --short
git add backend/app/services/recommend/prompts/need_extraction.md backend/app/services/recommend/prompts/product_recommend.md
git commit -m "docs: 完善推荐模块 Prompt 契约"
```

预期：提交成功；提交内容只包含推荐需求提取和推荐理由生成 Prompt 文档。

---

## 任务 12：数据契约文档

> 执行记录（2026-06-23）：已完成。`docs/data-contracts.md` 已登记模块 4 的 `/personalized`、`/hot`、`/related/{product_id}`，并补充保留的开发/运维辅助接口 `/products/rebuild-embeddings`。验证输出：`module 4 data contract ok`。

**文件：**
- 修改： `docs/data-contracts.md`

- [x] **步骤 1：用详细契约替换模块 4 章节**

在 `docs/data-contracts.md` 中，将当前模块 4 章节：

```markdown
### 模块 4 推荐 `/api/recommend`
- `POST /personalized` · `GET /hot` · `GET /related/{product_id}`
```

替换为：

```markdown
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
      "score": 0.92,
      "reason": "价格合适，风格贴合送礼需求"
    }
  ],
  "debug_info": {
    "fallback": false,
    "retrieval_count": 20,
    "filtered_count": 5,
    "route_reason": "用户需求可结构化，使用语义推荐"
  }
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
      "reason": "Mock 共购关系较强，适合作为搭配或相似推荐"
    }
  ]
}
```
```

- [x] **步骤 2：验证数据契约包含所有端点**

运行：

```bash
python - <<'PY'
from pathlib import Path
text = Path('docs/data-contracts.md').read_text(encoding='utf-8')
for needle in ['/personalized', '/hot', '/related/{product_id}', '/products/rebuild-embeddings', 'need_tags', 'debug_info', 'rebuilt_count']:
    assert needle in text, needle
print('module 4 data contract ok')
PY
```

预期输出包含 `module 4 data contract ok`.

- [ ] **步骤 3：提交本地 Git**

> 说明：本会话未自动提交；可在你确认后单独提交。

运行：

```bash
git status --short
git add docs/data-contracts.md
git commit -m "docs: 完善推荐模块数据契约"
```

预期：提交成功；提交内容只包含 `docs/data-contracts.md`。

---

## 任务 13：最终验证与验收场景

> 执行记录（2026-06-23）：已完成本地测试、服务层业务验证和 Docker HTTP 集成验证。`pytest` 结果 `131 passed, 3 warnings`；服务层业务验证覆盖 semantic / popular / collaborative；Docker 后端健康检查返回 `status: ok`，推荐接口返回 `code: 0`、`data.strategy: semantic` 和 3 个商品。

**文件：**
- 测试：全部后端测试
- Docker 集成验证：使用 `docker compose` 启动依赖与后端，验证容器环境可用

- [x] **步骤 1：运行完整后端测试套件**

运行：

```bash
cd backend && pytest -v
```

预期：所有测试通过，包括：
- `tests/test_health.py`
- `tests/recommend/test_schemas.py`
- `tests/recommend/test_mock_catalog.py`
- `tests/recommend/test_scoring.py`
- `tests/recommend/test_hot_recommender.py`
- `tests/recommend/test_need_extraction.py`
- `tests/recommend/test_semantic_recommender.py`
- `tests/recommend/test_collaborative.py`
- `tests/recommend/test_strategies.py`
- `tests/recommend/test_recommend_api.py`
- `tests/recommend/test_product_embedding.py`

- [x] **步骤 2：通过直接服务调用验证验收场景**

运行：

```bash
cd backend && python - <<'PY'
import asyncio
from app.schemas.recommend import ChatMessage, PersonalizedRequest
from app.services.recommend.strategies import recommend

async def main():
    cases = [
        '给女朋友买生日礼物，预算200左右，精致一点',
        '学生党宿舍好物，最好100以内',
        '推荐几款最近热门商品',
        '这个101有没有类似款',
    ]
    for text in cases:
        result = await recommend(
            PersonalizedRequest(
                conversation_history=[ChatMessage(role='user', content=text)],
                limit=3,
            ),
            db=None,
        )
        print(text, '=>', result.strategy, [p.name for p in result.products])
        assert result.products

asyncio.run(main())
PY
```

预期：打印 4 行策略和商品名称，且没有断言失败。

- [x] **步骤 3：Docker 后端集成验证**

运行：

```bash
docker compose build backend
docker compose up -d postgres redis milvus backend
curl http://localhost:8000/health
curl -s -X POST http://localhost:8000/api/recommend/personalized \
  -H 'Content-Type: application/json' \
  -d '{"conversation_history":[{"role":"user","content":"有没有适合送女朋友的礼物，预算200左右，精致一点"}],"limit":3}'
```

预期：

- `/health` 返回 `status: ok`；
- 推荐接口返回 `code: 0`、`data.strategy: semantic` 和 3 个商品。

- [ ] **步骤 4：提交最终验证记录**

> 说明：最终验证记录已写入本文档；本会话未自动提交，等待你确认后再提交。

如果最终验证需要补充文档说明，先修改对应文档，然后提交：

```bash
git status --short
git add docs/2026-06-16-module4-recommend-engine-implementation-plan.md
git commit -m "docs: 更新推荐模块实施计划验收说明"
```

如果没有任何文档或代码变化，则不需要提交；保留当前工作区干净即可。

---

## 实施说明

### 为什么先使用 Mock 商品目录

当前 `Product` ORM 模型已有 `sales_count`、`description` 和 `image_url`，但还没有 `tags` 或 `rating`。Mock 商品目录补齐这些推荐关键字段，使模块 4 可以在模块 3 完成商品元数据前展示企业级推荐行为。

### 升级到真实 PostgreSQL 商品数据的接缝

当模块 3 提供完整商品字段后，用一个将 ORM 行映射为 `RecommendedProduct` 的 repository 函数替换 `mock_catalog.list_products()`。保持 `RecommendedProduct` 不变，这样 API、Agent 和前端都无需改动。

### 升级到 Milvus 的接缝

当商品 Embedding 就绪后，替换 `llm_recommender.recommend()` 中的排序输入：

```python
products = list_products(category=needs.category_intent)
```

替换为一个返回 `list[RecommendedProduct]` 的商品向量搜索函数。保留 `rank_by_tags()` 作为第二阶段过滤/排序器。

### 升级到 LLM 需求提取的接缝

保持 `extract_needs()` 作为公开函数。新增内部 LLM 提取函数，并与当前规则提取结果合并。预算和显式约束仍应以规则结果为准。

---

## 自检清单

- 测试基建：Task 0 提供 `pytest.ini`（`asyncio_mode = auto`）、`tests/recommend/__init__.py` 和覆盖 `get_db` 的 conftest，保证后续异步测试和 API 测试可在 Mock-first / 无 DB 环境下运行。
- 规格覆盖：契约、Mock 优先实现、热门推荐、语义推荐、关联推荐、策略路由、商品向量化准备、API 接线、测试和文档都已映射到具体任务。
- 占位符扫描：计划避免了未完成标记，并包含具体文件路径、命令、代码片段和预期输出。
- 类型一致性：`PersonalizedRequest`、`NeedTags`、`RecommendedProduct`、`RecommendationResult`、`top_n`、`related`、`extract_needs` 和 `strategies.recommend` 在各任务中使用一致的签名。
- 过渡状态：Task 1 注明了新旧 `PersonalizedRequest` 的并存关系，Task 9 注明了删除旧本地类的时机。
