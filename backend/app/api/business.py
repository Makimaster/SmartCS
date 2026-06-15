"""业务接口：订单 / 物流 / 售后 / 商品（模块 3 负责）。"""
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.response import ok

router = APIRouter()


class OrderQueryRequest(BaseModel):
    phone: str


class TicketCreateRequest(BaseModel):
    order_id: int
    user_id: int
    type: str  # return / exchange / refund / complaint
    description: str


# ---- 订单 ----
@router.post("/order/query")
async def query_orders(req: OrderQueryRequest):
    """按手机号查询最近订单。TODO(模块3): order_service。"""
    return ok({"phone": req.phone, "orders": []})


@router.get("/order/{order_id}")
async def get_order(order_id: int):
    """单订单详情。TODO(模块3)。"""
    return ok({"order_id": order_id})


# ---- 物流 ----
@router.get("/logistics/{order_id}")
async def track_logistics(order_id: int):
    """物流轨迹。TODO(模块3): logistics_service。"""
    return ok({"order_id": order_id, "tracks": []})


# ---- 售后 ----
@router.post("/ticket/create")
async def create_ticket(req: TicketCreateRequest):
    """创建售后工单。TODO(模块3): ticket_service。"""
    return ok({"ticket_id": None, "status": "created"})


@router.get("/ticket/{ticket_id}")
async def get_ticket(ticket_id: int):
    """查询工单进度。TODO(模块3)。"""
    return ok({"ticket_id": ticket_id})


@router.get("/ticket/policy/{type}")
async def get_policy(type: str):
    """查询售后政策。TODO(模块3)。"""
    return ok({"type": type, "policy": ""})


# ---- 商品 ----
@router.get("/products/search")
async def search_products(
    keyword: str = "",
    category: str = "",
    min_price: float = 0,
    max_price: float = 0,
    page: int = 1,
    size: int = 20,
):
    """商品搜索（分页）。TODO(模块3): product_service。"""
    return ok({"items": [], "total": 0, "page": page, "size": size})


@router.get("/products/{product_id}")
async def get_product(product_id: int):
    """商品详情。TODO(模块3)。"""
    return ok({"product_id": product_id})
