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


class ProductCreateRequest(BaseModel):
    name: str
    category: str
    price: float
    stock: int = 0
    sales_count: int = 0
    description: str | None = None
    image_url: str | None = None


class ProductUpdateRequest(BaseModel):
    name: str | None = None
    category: str | None = None
    price: float | None = None
    stock: int | None = None
    sales_count: int | None = None
    description: str | None = None
    image_url: str | None = None


# ---- 订单 ----
@router.post(
    "/order/query",
    name="手机号查询订单",
    summary="手机号查询订单",
    description="根据用户手机号查询最近订单，返回手机号和订单列表。",
)
async def query_orders(req: OrderQueryRequest, db: AsyncSession = Depends(get_db)):
    """按手机号查询最近订单。"""
    orders = await order_service.query_by_phone(db, req.phone)
    return ok({"phone": req.phone, "orders": orders})


@router.get(
    "/order/{order_id}",
    name="订单详情",
    summary="订单详情",
    description="根据订单 ID 查询单个订单详情，包含用户、金额、状态和商品明细。",
)
async def get_order(order_id: int, db: AsyncSession = Depends(get_db)):
    """单订单详情。"""
    detail = await order_service.get_detail(db, order_id)
    if detail is None:
        raise NotFoundError(f"订单 {order_id} 不存在")
    return ok(detail)


# ---- 物流 ----
@router.get(
    "/logistics/{order_id}",
    name="物流轨迹",
    summary="物流轨迹",
    description="根据订单 ID 查询物流公司、运单号和物流轨迹节点。",
)
async def track_logistics(order_id: int, db: AsyncSession = Depends(get_db)):
    """物流轨迹。"""
    result = await logistics_service.track(db, order_id)
    if result is None:
        raise NotFoundError(f"订单 {order_id} 暂无物流信息")
    return ok(result)


# ---- 售后 ----
@router.post(
    "/ticket/create",
    name="创建售后工单",
    summary="创建售后工单",
    description="根据用户、订单、售后类型和问题描述创建售后工单。",
)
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


@router.get(
    "/tickets",
    name="工单列表",
    summary="工单列表",
    description="分页查询售后工单列表，支持按状态筛选。",
)
async def list_tickets(
    status: str | None = None,
    page: int = 1,
    size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """工单列表（分页 + 状态筛选）。"""
    result = await ticket_service.list_tickets(db, status=status, page=page, size=size)
    return ok(result)


@router.get(
    "/ticket/{ticket_id}",
    name="工单详情",
    summary="工单详情",
    description="根据工单 ID 查询售后工单进度和详情。",
)
async def get_ticket(ticket_id: int, db: AsyncSession = Depends(get_db)):
    """查询工单进度。"""
    progress = await ticket_service.get_progress(db, ticket_id)
    if progress is None:
        raise NotFoundError(f"工单 {ticket_id} 不存在")
    return ok(progress)


@router.put(
    "/ticket/{ticket_id}",
    name="更新工单状态",
    summary="更新工单状态",
    description="根据工单 ID 更新售后工单状态，供人工客服后台流转使用。",
)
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


@router.get(
    "/ticket/policy/{type}",
    name="售后政策",
    summary="售后政策",
    description="根据售后类型查询退货、换货、退款或投诉处理政策。",
)
async def get_policy(type: str):
    """查询售后政策。"""
    return ok(await ticket_service.get_policy(type))


# ---- 商品 ----
@router.post(
    "/products",
    name="创建商品",
    summary="创建商品",
    description="创建商品后自动同步单条商品向量到 Milvus。",
)
async def create_product(req: ProductCreateRequest, db: AsyncSession = Depends(get_db)):
    """创建商品并自动同步商品向量。"""
    product = await product_service.create(db, req.model_dump())
    return ok(product)


@router.get(
    "/products/search",
    name="商品搜索",
    summary="商品搜索",
    description="按关键词、类目和价格区间分页搜索商品。",
)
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


@router.get(
    "/products/{product_id}",
    name="商品详情",
    summary="商品详情",
    description="根据商品 ID 查询商品名称、类目、价格、库存、销量和描述。",
)
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    """商品详情。"""
    detail = await product_service.get_detail(db, product_id)
    if detail is None:
        raise NotFoundError(f"商品 {product_id} 不存在")
    return ok(detail)


@router.put(
    "/products/{product_id}",
    name="更新商品",
    summary="更新商品",
    description="更新商品后自动同步单条商品向量到 Milvus。",
)
async def update_product(
    product_id: int,
    req: ProductUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """更新商品并自动同步商品向量。"""
    payload = req.model_dump(exclude_unset=True)
    product = await product_service.update(db, product_id, payload)
    if product is None:
        raise NotFoundError(f"商品 {product_id} 不存在")
    return ok(product)
