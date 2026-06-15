"""SQLAlchemy ORM 模型。导入聚合，方便 Alembic 自动发现。"""
from app.models.base import Base
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.shipment import Shipment
from app.models.ticket import Ticket
from app.models.user import User

__all__ = [
    "Base",
    "User",
    "Product",
    "Order",
    "OrderItem",
    "Shipment",
    "Ticket",
]
