"""模块 3 业务服务测试夹具。

用内存 SQLite 异步引擎建表 + 灌少量种子数据，让 service 层在无真实
PostgreSQL 环境下也能完整测试。
"""
from datetime import datetime

import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models import Order, OrderItem, Product, Shipment, User


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    from app.models.base import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        # ── 种子数据 ──
        user = User(phone="13800000001", name="测试用户")
        session.add(user)
        await session.flush()

        p1 = Product(
            name="透明防摔手机壳", category="3C数码", price=39.0, stock=100,
            sales_count=2450, description="四角防摔",
        )
        p2 = Product(
            name="星黛露毛绒公仔", category="礼品", price=159.0, stock=50,
            sales_count=1180, description="高颜值毛绒公仔",
        )
        session.add_all([p1, p2])
        await session.flush()

        order = Order(user_id=user.id, total_amount=198.0, status="已发货")
        session.add(order)
        await session.flush()

        session.add_all([
            OrderItem(order_id=order.id, product_id=p1.id, quantity=1, unit_price=39.0),
            OrderItem(order_id=order.id, product_id=p2.id, quantity=1, unit_price=159.0),
        ])
        session.add(
            Shipment(
                order_id=order.id, tracking_no="SF123456789012", carrier="顺丰速运",
                status="已发货", estimated_delivery=datetime(2026, 6, 25, 12, 0, 0),
            )
        )
        await session.commit()

        # 把关键 id 挂到 session 上，方便测试取用
        session.seed = {"user_id": user.id, "order_id": order.id, "p1": p1.id, "p2": p2.id}
        yield session

    await engine.dispose()
