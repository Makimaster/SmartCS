"""售后工单表。"""
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Ticket(Base, TimestampMixin):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str]  # return / exchange / refund / complaint
    status: Mapped[str] = mapped_column(default="pending")  # pending/processing/done
    description: Mapped[str | None]
    sentiment_score: Mapped[int | None]  # 转人工时记录的情感分 1-5
