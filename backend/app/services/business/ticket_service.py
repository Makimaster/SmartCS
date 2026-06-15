"""售后工单逻辑（模块 3.2）。"""
from sqlalchemy.ext.asyncio import AsyncSession


async def create(db: AsyncSession, **fields) -> int:
    """创建工单，返回 ticket_id。TODO(模块3)。"""
    raise NotImplementedError


async def get_progress(db: AsyncSession, ticket_id: int) -> dict | None:
    """查询工单进度。TODO(模块3)。"""
    raise NotImplementedError


async def get_policy(policy_type: str) -> dict:
    """查询售后政策（退货条件、运费承担等）。TODO(模块3)。"""
    raise NotImplementedError
