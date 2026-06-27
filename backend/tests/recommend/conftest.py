"""推荐模块测试夹具。

推荐 API 路由通过 Depends(get_db) 注入数据库会话，而 get_db 会连接真实
PostgreSQL。这里覆盖该依赖，让无数据库的 API 测试仍可验证响应结构。
"""
from app.db.session import get_db
from app.main import app


async def _override_get_db():
    yield None


app.dependency_overrides[get_db] = _override_get_db
