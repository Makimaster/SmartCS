"""业务接口：订单 / 物流 / 售后 / 商品（模块 3）。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.response import ok
from app.db.session import get_db
from app.services.business import (
    logistics_service,
    order_service,
    product_service,
    ticket_service,
)

router = APIRouter()


class OrderQueryRequest(BaseModel):
    phone: str


class TicketCreateRequest(BaseModel):
    user_id: int
    type: str  # return / exchange / refund / complaint
    description: str
    order_id: int | None = None


class TicketStatusRequest(BaseModel):
    status: str


# ---- 订单 ----
@router.post("/order/query")
async def query_orders(req: OrderQueryRequest, db: AsyncSession = Depends(get_db)):
    """按手机号查询最近订单。"""
    orders = await order_service.query_by_phone(db, req.phone)
    return ok({"phone": req.phone, "orders": orders})


@router.get("/order/{order_id}")
async def get_order(order_id: int, db: AsyncSession = Depends(get_db)):
    """单订单详情。"""
    detail = await order_service.get_detail(db, order_id)
    if detail is None:
        raise NotFoundError(f"订单 {order_id} 不存在")
    return ok(detail)


# ---- 物流 ----
@router.get("/logistics/{order_id}")
async def track_logistics(order_id: int, db: AsyncSession = Depends(get_db)):
    """物流轨迹。"""
    result = await logistics_service.track(db, order_id)
    if result is None:
        raise NotFoundError(f"订单 {order_id} 暂无物流信息")
    return ok(result)


# ---- 售后 ----
@router.post("/ticket/create")
async def create_ticket(req: TicketCreateRequest, db: AsyncSession = Depends(get_db)):
    """创建售后工单。"""
    ticket_id = await ticket_service.create(
        db,
        user_id=req.user_id,
        type=req.type,
        description=req.description,
        order_id=req.order_id,
    )
    return ok({"ticket_id": ticket_id, "status": "pending"})


@router.get("/tickets")
async def list_tickets(
    status: str | None = None,
    page: int = 1,
    size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """工单列表（分页 + 状态筛选）。"""
    result = await ticket_service.list_tickets(db, status=status, page=page, size=size)
    return ok(result)


@router.get("/ticket/{ticket_id}")
async def get_ticket(ticket_id: int, db: AsyncSession = Depends(get_db)):
    """查询工单进度。"""
    progress = await ticket_service.get_progress(db, ticket_id)
    if progress is None:
        raise NotFoundError(f"工单 {ticket_id} 不存在")
    return ok(progress)


@router.put("/ticket/{ticket_id}")
async def update_ticket_status(
    ticket_id: int,
    req: TicketStatusRequest,
    db: AsyncSession = Depends(get_db),
):
    """更新工单状态。"""
    progress = await ticket_service.update_status(db, ticket_id, req.status)
    if progress is None:
        raise NotFoundError(f"工单 {ticket_id} 不存在")
    return ok(progress)


@router.get("/ticket/policy/{type}")
async def get_policy(type: str):
    """查询售后政策。"""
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
    """商品搜索（分页）。"""
    result = await product_service.search(
        db,
        keyword=keyword,
        category=category,
        min_price=min_price,
        max_price=max_price,
        page=page,
        size=size,
    )
    return ok(result)


@router.get("/products/{product_id}")
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    """商品详情。"""
    detail = await product_service.get_detail(db, product_id)
    if detail is None:
        raise NotFoundError(f"商品 {product_id} 不存在")
    return ok(detail)
