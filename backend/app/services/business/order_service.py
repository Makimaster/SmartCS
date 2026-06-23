"""订单查询逻辑（模块 3.2）。

签名稳定（模块 5 Agent 编排会注册为 Tool），返回 dict / list[dict]
而非 ORM 对象，便于路由层直接 JSON 化。
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User


def _order_to_dict(order: Order, items_with_name: list[tuple[OrderItem, str]]) -> dict:
    return {
        "order_id": order.id,
        "user_id": order.user_id,
        "total_amount": float(order.total_amount),
        "status": order.status,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
        "items": [
            {
                "product_id": it.product_id,
                "product_name": name,
                "quantity": it.quantity,
                "unit_price": float(it.unit_price),
            }
            for it, name in items_with_name
        ],
    }


async def query_by_phone(db: AsyncSession, phone: str, limit: int = 10) -> list[dict]:
    """按手机号查询最近订单（按创建时间倒序），带商品明细。

    手机号查不到用户时返回空列表（而非 404），让上层友好提示。
    """
    user = (await db.execute(select(User).where(User.phone == phone))).scalar_one_or_none()
    if user is None:
        return []

    stmt = (
        select(Order)
        .where(Order.user_id == user.id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
        .limit(limit)
    )
    orders = (await db.execute(stmt)).scalars().all()
    if not orders:
        return []

    # 一次性把所有 product 名称查出来，避免 N+1。
    pids = {it.product_id for o in orders for it in o.items}
    name_map: dict[int, str] = {}
    if pids:
        rows = (
            await db.execute(select(Product.id, Product.name).where(Product.id.in_(pids)))
        ).all()
        name_map = {pid: pname for pid, pname in rows}

    return [
        _order_to_dict(o, [(it, name_map.get(it.product_id, "")) for it in o.items])
        for o in orders
    ]


async def get_detail(db: AsyncSession, order_id: int) -> dict | None:
    """单订单详情（含商品明细）。不存在时抛 NotFoundError。"""
    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.items))
    )
    order = (await db.execute(stmt)).scalar_one_or_none()
    if order is None:
        raise NotFoundError(f"订单 {order_id} 不存在")

    name_map: dict[int, str] = {}
    if order.items:
        pids = {it.product_id for it in order.items}
        rows = (
            await db.execute(select(Product.id, Product.name).where(Product.id.in_(pids)))
        ).all()
        name_map = {pid: pname for pid, pname in rows}

    return _order_to_dict(order, [(it, name_map.get(it.product_id, "")) for it in order.items])
