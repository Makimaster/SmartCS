"""订单查询逻辑（模块 3.2）。"""
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Order, Product, User


def _fmt_dt(value) -> str | None:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _order_brief(order: Order) -> dict:
    return {
        "order_id": order.id,
        "user_id": order.user_id,
        "total_amount": float(order.total_amount),
        "status": order.status,
        "created_at": _fmt_dt(order.created_at),
    }


async def query_by_phone(db: AsyncSession, phone: str, limit: int = 50) -> list[dict]:
    """按手机号查询最近订单（倒序），默认 50 条。手机号不存在时返回空列表。"""
    user = (
        await db.execute(select(User).where(User.phone == phone))
    ).scalar_one_or_none()
    if user is None:
        return []

    orders = (
        (
            await db.execute(
                select(Order)
                .where(Order.user_id == user.id)
                .order_by(desc(Order.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [_order_brief(o) for o in orders]


async def get_detail(db: AsyncSession, order_id: int) -> dict | None:
    """单订单详情（含商品明细）。订单不存在返回 None。"""
    order = (
        await db.execute(
            select(Order).where(Order.id == order_id).options(selectinload(Order.items))
        )
    ).scalar_one_or_none()
    if order is None:
        return None

    product_ids = [item.product_id for item in order.items]
    products: dict[int, Product] = {}
    if product_ids:
        rows = (
            (await db.execute(select(Product).where(Product.id.in_(product_ids))))
            .scalars()
            .all()
        )
        products = {p.id: p for p in rows}

    items = [
        {
            "product_id": item.product_id,
            "name": products[item.product_id].name if item.product_id in products else "未知商品",
            "quantity": item.quantity,
            "unit_price": float(item.unit_price),
        }
        for item in order.items
    ]

    detail = _order_brief(order)
    detail["items"] = items
    return detail
