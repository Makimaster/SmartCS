"""商品查询逻辑（模块 3.2）。"""
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Product
from app.services.recommend import product_embedding


def _product_dict(p: Product) -> dict:
    return {
        "product_id": p.id,
        "name": p.name,
        "category": p.category,
        "price": float(p.price),
        "stock": p.stock,
        "sales_count": p.sales_count,
        "description": p.description,
        "image_url": p.image_url,
    }


async def search(
    db: AsyncSession,
    keyword: str = "",
    category: str = "",
    min_price: float | None = None,
    max_price: float | None = None,
    page: int = 1,
    size: int = 20,
) -> dict:
    """商品搜索（分页）。返回 {items, total, page, size}。"""
    conditions = []
    if keyword:
        conditions.append(Product.name.ilike(f"%{keyword}%"))
    if category:
        conditions.append(Product.category == category)
    if min_price is not None:
        conditions.append(Product.price >= min_price)
    if max_price is not None:
        conditions.append(Product.price <= max_price)

    total = (
        await db.execute(
            select(func.count()).select_from(Product).where(*conditions)
        )
    ).scalar_one()

    page = max(1, page)
    size = max(1, min(size, 100))
    rows = (
        (
            await db.execute(
                select(Product)
                .where(*conditions)
                .order_by(Product.sales_count.desc())
                .offset((page - 1) * size)
                .limit(size)
            )
        )
        .scalars()
        .all()
    )

    return {
        "items": [_product_dict(p) for p in rows],
        "total": total,
        "page": page,
        "size": size,
    }


async def get_detail(db: AsyncSession, product_id: int) -> dict | None:
    """商品详情。不存在返回 None。"""
    product = (
        await db.execute(select(Product).where(Product.id == product_id))
    ).scalar_one_or_none()
    if product is None:
        return None
    return _product_dict(product)


async def create(db: AsyncSession, payload: dict) -> dict:
    """创建商品并同步单条商品向量。"""
    product = Product(
        name=payload["name"],
        category=payload["category"],
        price=payload["price"],
        stock=payload.get("stock", 0),
        sales_count=payload.get("sales_count", 0),
        description=payload.get("description"),
        image_url=payload.get("image_url"),
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    await product_embedding.sync_product(product.id, db=db)
    return _product_dict(product)


async def update(db: AsyncSession, product_id: int, payload: dict) -> dict | None:
    """更新商品并同步单条商品向量。"""
    product = (
        await db.execute(select(Product).where(Product.id == product_id))
    ).scalar_one_or_none()
    if product is None:
        return None

    for field in [
        "name",
        "category",
        "price",
        "stock",
        "sales_count",
        "description",
        "image_url",
    ]:
        if field in payload:
            setattr(product, field, payload[field])

    await db.commit()
    await db.refresh(product)
    await product_embedding.sync_product(product.id, db=db)
    return _product_dict(product)


async def delete_embedding(product_id: int) -> bool:
    """删除商品对应的向量索引。"""
    return await product_embedding.delete_product(product_id)
