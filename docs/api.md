# API 文档

后端启动后，FastAPI 自动生成交互式文档：

- Swagger UI： http://localhost:8000/docs
- ReDoc：      http://localhost:8000/redoc
- 健康检查：    http://localhost:8000/health

接口字段契约见 [data-contracts.md](./data-contracts.md)。各模块完善路由后，
Swagger 会自动反映最新接口，无需手动维护本文件的字段细节。
