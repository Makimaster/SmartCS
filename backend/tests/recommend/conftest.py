"""推荐模块测试夹具。

Mock-first 阶段服务层不真正使用数据库会话，但 API 路由通过 Depends(get_db)
注入，而 get_db 会连接真实 PostgreSQL。这里覆盖该依赖，让 API 测试在无 DB
环境下也能运行。
"""
from app.db.session import get_db
from app.main import app


async def _override_get_db():
    yield None


app.dependency_overrides[get_db] = _override_get_db
