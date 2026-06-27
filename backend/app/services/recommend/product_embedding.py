"""商品向量化与 Milvus 商品检索。"""
import asyncio
import logging

from pymilvus import CollectionSchema, DataType, FieldSchema, MilvusClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.product import Product
from app.schemas.recommend import RecommendedProduct
from app.services.knowledge import embedding

logger = logging.getLogger(__name__)

COLLECTION_NAME = "product_embeddings"

FIELD_PRODUCT_ID = "product_id"
FIELD_NAME = "name"
FIELD_CATEGORY = "category"
FIELD_PRICE = "price"
FIELD_DESCRIPTION = "description"
FIELD_IMAGE_URL = "image_url"
FIELD_SALES_COUNT = "sales_count"
FIELD_STOCK = "stock"
FIELD_DENSE_VECTOR = "dense_vector"

MAX_NAME_LENGTH = 256
MAX_CATEGORY_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 2048
MAX_IMAGE_URL_LENGTH = 512

_client: MilvusClient | None = None


def _get_client() -> MilvusClient:
    global _client
    if _client is None:
        _client = MilvusClient(
            uri=f"http://{settings.MILVUS_HOST}:{settings.MILVUS_PORT}",
        )
    return _client


async def _run_sync(func, *args, **kwargs):
    return await asyncio.to_thread(func, *args, **kwargs)


def _truncate(value: str | None, max_length: int) -> str:
    if not value:
        return ""
    return value[:max_length]


def _hit_to_product(hit: dict) -> RecommendedProduct:
    entity = hit.get("entity", {})
    score = float(hit.get("distance", 0) or 0)
    stock = entity.get(FIELD_STOCK)
    return RecommendedProduct(
        product_id=int(entity.get(FIELD_PRODUCT_ID, hit.get("id", 0))),
        name=entity.get(FIELD_NAME, ""),
        category=entity.get(FIELD_CATEGORY, ""),
        price=float(entity.get(FIELD_PRICE, 0) or 0),
        description=entity.get(FIELD_DESCRIPTION, ""),
        tags=[],
        image_url=entity.get(FIELD_IMAGE_URL) or None,
        stock=int(stock) if stock is not None else None,
        score=score,
        reason="通过 Milvus 商品向量语义召回，和当前需求文本相似。",
    )


def _search_output_fields(include_stock: bool = True) -> list[str]:
    fields = [
        FIELD_PRODUCT_ID,
        FIELD_NAME,
        FIELD_CATEGORY,
        FIELD_PRICE,
        FIELD_DESCRIPTION,
        FIELD_IMAGE_URL,
        FIELD_SALES_COUNT,
    ]
    if include_stock:
        fields.append(FIELD_STOCK)
    return fields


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


def build_db_product_text(product: Product | None) -> str:
    """构建真实商品表的向量化文本。"""
    if product is None:
        return ""
    parts = [
        product.name,
        product.category,
        product.description or "",
        f"价格 {float(product.price):.2f}",
        f"销量 {product.sales_count}",
        "有库存" if product.stock > 0 else "无库存",
    ]
    return " ".join(part for part in parts if part).strip()


async def init_product_collection() -> None:
    """创建商品向量 collection 与索引（幂等）。"""
    client = _get_client()

    def _init():
        if client.has_collection(COLLECTION_NAME):
            client.load_collection(COLLECTION_NAME)
            return

        fields = [
            FieldSchema(
                name=FIELD_PRODUCT_ID,
                dtype=DataType.INT64,
                is_primary=True,
                description="商品 ID",
            ),
            FieldSchema(
                name=FIELD_NAME,
                dtype=DataType.VARCHAR,
                max_length=MAX_NAME_LENGTH,
                description="商品名称",
            ),
            FieldSchema(
                name=FIELD_CATEGORY,
                dtype=DataType.VARCHAR,
                max_length=MAX_CATEGORY_LENGTH,
                description="商品类目",
            ),
            FieldSchema(
                name=FIELD_PRICE,
                dtype=DataType.DOUBLE,
                description="商品价格",
            ),
            FieldSchema(
                name=FIELD_DESCRIPTION,
                dtype=DataType.VARCHAR,
                max_length=MAX_DESCRIPTION_LENGTH,
                description="商品描述",
            ),
            FieldSchema(
                name=FIELD_IMAGE_URL,
                dtype=DataType.VARCHAR,
                max_length=MAX_IMAGE_URL_LENGTH,
                description="商品图片",
            ),
            FieldSchema(
                name=FIELD_SALES_COUNT,
                dtype=DataType.INT64,
                description="销量",
            ),
            FieldSchema(
                name=FIELD_STOCK,
                dtype=DataType.INT64,
                description="库存",
            ),
            FieldSchema(
                name=FIELD_DENSE_VECTOR,
                dtype=DataType.FLOAT_VECTOR,
                dim=settings.EMBEDDING_DIM,
                description="商品 dense 向量",
            ),
        ]
        schema = CollectionSchema(fields=fields, description="商品向量检索库")
        client.create_collection(collection_name=COLLECTION_NAME, schema=schema)

        index_params = client.prepare_index_params()
        index_params.add_index(
            field_name=FIELD_DENSE_VECTOR,
            index_type="HNSW",
            metric_type="COSINE",
            params={"M": 16, "efConstruction": 256},
        )
        client.create_index(collection_name=COLLECTION_NAME, index_params=index_params)
        client.load_collection(COLLECTION_NAME)

    await _run_sync(_init)


async def _insert_product(product: Product, dense_vector: list[float]) -> None:
    client = _get_client()
    row = {
        FIELD_PRODUCT_ID: product.id,
        FIELD_NAME: _truncate(product.name, MAX_NAME_LENGTH),
        FIELD_CATEGORY: _truncate(product.category, MAX_CATEGORY_LENGTH),
        FIELD_PRICE: float(product.price),
        FIELD_DESCRIPTION: _truncate(product.description, MAX_DESCRIPTION_LENGTH),
        FIELD_IMAGE_URL: _truncate(product.image_url, MAX_IMAGE_URL_LENGTH),
        FIELD_SALES_COUNT: int(product.sales_count),
        FIELD_STOCK: int(product.stock),
        FIELD_DENSE_VECTOR: dense_vector,
    }

    def _upsert():
        client.delete(collection_name=COLLECTION_NAME, filter=f"{FIELD_PRODUCT_ID} == {product.id}")
        client.insert(collection_name=COLLECTION_NAME, data=[row])

    await _run_sync(_upsert)


async def delete_product(product_id: int) -> bool:
    """删除单个商品向量。"""
    await init_product_collection()
    client = _get_client()

    def _delete():
        client.delete(
            collection_name=COLLECTION_NAME,
            filter=f"{FIELD_PRODUCT_ID} == {product_id}",
        )

    await _run_sync(_delete)
    return True


async def sync_product(product_id: int, db: AsyncSession | None = None) -> bool:
    """同步单个真实商品向量。"""
    if db is None:
        return False

    if db is not None:
        result = await db.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        text = build_db_product_text(product)
        if not product or not text:
            return False
        await init_product_collection()
        dense_vector = (await embedding.embed_dense([text]))[0]
        await _insert_product(product, dense_vector)
        return True

    return False


async def rebuild_all(db: AsyncSession | None = None) -> int:
    """全量重建商品向量，传入 db 时读取真实商品表并写入 Milvus。"""
    if db is None:
        return 0

    if db is not None:
        result = await db.execute(select(Product))
        products = result.scalars().all()
        if not products:
            return 0
        texts = [build_db_product_text(product) for product in products]
        pairs = [(product, text) for product, text in zip(products, texts, strict=True) if text]
        if not pairs:
            return 0
        await init_product_collection()
        vectors = await embedding.embed_dense([text for _, text in pairs])
        for product, dense_vector in zip((product for product, _ in pairs), vectors, strict=True):
            await _insert_product(product, dense_vector)
        return len(pairs)

    return 0


async def search_products(
    query: str,
    limit: int = 5,
    category: str | None = None,
) -> list[RecommendedProduct]:
    """使用商品向量 collection 语义召回商品。"""
    if not query.strip():
        return []

    try:
        await init_product_collection()
        dense_vector = (await embedding.embed_dense([query]))[0]
        client = _get_client()
    except Exception as exc:
        logger.warning("商品向量检索初始化失败，将由上层降级到真实商品表: %s", exc)
        return []

    def _search():
        filter_expr = f'{FIELD_CATEGORY} == "{category}"' if category else None
        search_kwargs = {
            "collection_name": COLLECTION_NAME,
            "data": [dense_vector],
            "anns_field": FIELD_DENSE_VECTOR,
            "search_params": {"metric_type": "COSINE", "params": {"ef": 128}},
            "limit": limit,
            "filter": filter_expr,
            "output_fields": _search_output_fields(include_stock=True),
        }
        try:
            results = client.search(**search_kwargs)
        except Exception as exc:
            if FIELD_STOCK not in str(exc):
                raise
            search_kwargs["output_fields"] = _search_output_fields(include_stock=False)
            results = client.search(**search_kwargs)
        if not results:
            return []
        return [
            product for product in (_hit_to_product(hit) for hit in results[0])
            if product.stock is None or product.stock > 0
        ]

    try:
        return await _run_sync(_search)
    except Exception as exc:
        logger.warning("商品向量检索失败，将由上层降级到真实商品表: %s", exc)
        return []
