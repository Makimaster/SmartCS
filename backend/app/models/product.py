"""商品表。"""
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Product(Base, TimestampMixin):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(index=True)
    category: Mapped[str] = mapped_column(index=True)
    price: Mapped[float]
    stock: Mapped[int] = mapped_column(default=0)
    sales_count: Mapped[int] = mapped_column(default=0)  # 销量，用于热门推荐
    description: Mapped[str | None]
    image_url: Mapped[str | None]
