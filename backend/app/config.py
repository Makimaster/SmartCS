"""全局配置管理。

通过环境变量 / .env 文件加载配置，全项目统一从这里读取，禁止散落的硬编码。
"""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # ---- 应用 ----
    APP_NAME: str = "SmartCS"
    DEBUG: bool = True
    API_PREFIX: str = "/api"

    # ---- PostgreSQL ----
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "smartcs"
    POSTGRES_PASSWORD: str = "smartcs"
    POSTGRES_DB: str = "smartcs"

    # ---- Redis ----
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0

    # ---- Milvus ----
    MILVUS_HOST: str = "localhost"
    MILVUS_PORT: int = 19530

    # ---- LLM ----
    LLM_PROVIDER: str = "qwen"  # qwen | deepseek
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = "qwen-plus"
    LLM_TEMPERATURE: float = 0.7

    # ---- Embedding / Reranker ----
    EMBEDDING_MODEL: str = "text-embedding-v4"  # DashScope / 百炼文本向量模型名
    EMBEDDING_API_KEY: str = ""                  # DashScope API Key，也可通过 DASHSCOPE_API_KEY 环境变量
    EMBEDDING_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    EMBEDDING_DIM: int = 1024                    # dense 向量维度
    EMBEDDING_BATCH_SIZE: int = 32               # 每批向量化条数
    EMBEDDING_MAX_CONCURRENCY: int = 5           # 并发请求数上限
    RERANKER_MODEL: str = "gte-rerank-v2"
    RERANK_API_KEY: str = ""                     # DashScope Rerank API Key（空则复用 EMBEDDING_API_KEY）

    # ---- 检索 ----
    MIN_RELEVANCE_SCORE: float = 0.3             # Reranker 最低相关性分数阈值（低于此值拒绝）
    RAG_CACHE_TTL: int = 3600                    # Redis 检索结果缓存 TTL（秒），默认 1h
    RRF_K: int = 60                              # RRF 融合参数 k
    RETRIEVE_CANDIDATE_TOP_K: int = 20           # 两路检索各召回数量
    RECOMMEND_ALLOW_MOCK_FALLBACK: bool = False  # 仅测试/演示允许 mock 兜底
    RECOMMEND_NEED_EXTRACTION_TIMEOUT_SECONDS: float = 1.5  # 需求补全的最大等待时间
    RECOMMEND_VECTOR_SEARCH_TIMEOUT_SECONDS: float = 4.0

    # ---- 文件上传 ----
    UPLOAD_DIR: str = "/tmp/smartcs_uploads"

    # ---- HuggingFace ----
    HF_ENDPOINT: str = "https://hf-mirror.com"

    # ---- 会话 ----
    SESSION_TTL_SECONDS: int = 1800  # 30 分钟
    MAX_DIALOG_TURNS: int = 10

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, value: object) -> object:
        if isinstance(value, str) and value.lower() in {"release", "prod", "production"}:
            return False
        return value

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
