"""业务接口：订单 / 物流 / 售后 / 商品（模块 3）。

路由层职责：参数校验 + 调 services/business/* + 用 ok() 统一封装。
真正的业务逻辑在 services 层；模块 5 Agent 会直接复用 services 层函数。
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.response import ok
from app.db.session import get_db
from app.services.business import (
    logistics_service,
    order_service,
    product_service,
    ticket_service,
)

router = APIRouter()


# ---- 请求体 schema ----
class OrderQueryRequest(BaseModel):
    phone: str = Field(..., min_length=4, description="用户手机号")
    limit: int = Field(10, ge=1, le=50, description="最多返回多少条订单，默认 10")


class TicketCreateRequest(BaseModel):
    user_id: int
    type: str = Field(..., description="return / exchange / refund / complaint")
    order_id: int | None = None
    description: str | None = None
    sentiment_score: int | None = Field(None, ge=1, le=5)


# ---- 订单 ----
@router.post("/order/query")
async def query_orders(req: OrderQueryRequest, db: AsyncSession = Depends(get_db)):
    """按手机号查询最近订单。"""
    orders = await order_service.query_by_phone(db, req.phone, req.limit)
    return ok({"phone": req.phone, "orders": orders})


@router.get("/order/{order_id}")
async def get_order(order_id: int, db: AsyncSession = Depends(get_db)):
    """单订单详情（含商品明细）。"""
    detail = await order_service.get_detail(db, order_id)
    return ok(detail)


# ---- 物流 ----
@router.get("/logistics/{order_id}")
async def track_logistics(order_id: int, db: AsyncSession = Depends(get_db)):
    """物流轨迹：快递公司 / 运单号 / 轨迹节点 / 预计送达。"""
    return ok(await logistics_service.track(db, order_id))


# ---- 售后 ----
@router.post("/ticket/create")
async def create_ticket(req: TicketCreateRequest, db: AsyncSession = Depends(get_db)):
    """创建售后工单。"""
    ticket_id = await ticket_service.create(db, **req.model_dump(exclude_none=True))
    return ok({"ticket_id": ticket_id, "status": "pending"})


@router.get("/ticket/{ticket_id}")
async def get_ticket(ticket_id: int, db: AsyncSession = Depends(get_db)):
    """查询工单进度。"""
    return ok(await ticket_service.get_progress(db, ticket_id))


@router.get("/ticket/policy/{type}")
async def get_policy(type: str):
    """查询售后政策（静态文案，无 DB 依赖）。"""
    return ok(await ticket_service.get_policy(type))


# ---- 商品 ----
@router.get("/products/search")
async def search_products(
    keyword: str = "",
    category: str = "",
    min_price: float | None = None,
    max_price: float | None = None,
    page: int = 1,
    size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """商品搜索（分页）。min/max_price 未传则不参与过滤。"""
    return ok(
        await product_service.search(
            db,
            keyword=keyword,
            category=category,
            min_price=min_price,
            max_price=max_price,
            page=page,
            size=size,
        )
    )


@router.get("/products/{product_id}")
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    """商品详情。"""
    return ok(await product_service.get_detail(db, product_id))
