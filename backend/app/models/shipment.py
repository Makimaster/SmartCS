"""物流表。"""
from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Shipment(Base, TimestampMixin):
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    tracking_no: Mapped[str | None]
    carrier: Mapped[str | None]  # 快递公司
    status: Mapped[str]
    estimated_delivery: Mapped[datetime | None]
