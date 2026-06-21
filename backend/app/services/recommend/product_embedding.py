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
