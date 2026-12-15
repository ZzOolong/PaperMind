# PaperMind 项目开发规范

## 架构与职责

- `frontend/` 使用 Vue 3、TypeScript、Vite、Element Plus、Pinia、Vue Router、Axios 和 ECharts。页面负责交互，状态放在 store，HTTP 请求集中在 API 模块。实际需要图表时再按需导入 ECharts。
- `backend/` 使用 FastAPI、Pydantic 2、SQLAlchemy 2 和 Alembic。入口组装路由。新增业务按域组织，用例层处理业务与事务，持久层处理查询，集成层处理外部调用。
- SQLite 保存业务事实，ChromaDB 保存可重建的向量索引，PyMuPDF 处理 PDF。数据库、原始文件和索引分别管理。
- LLM 和 Embedding 通过后端统一适配器调用。路由和业务代码依赖适配器接口。客户端、重试策略与供应商响应解析放在集成层。

## 编码与命名

- 开启 TypeScript strict。Vue 组件和页面用 PascalCase，函数变量用 camelCase，组合式函数用 use 前缀。外部数据先校验后使用。
- Python 模块和函数用 snake_case，类用 PascalCase，常量用 UPPER_SNAKE_CASE。公开函数声明类型，提交前运行 Ruff。
- 数据库以 snake_case 命名。表结构改动随 Alembic 修订提交，检查外键、索引、旧数据及回退路径。
- 避免无效控件、假数据接口和提前创建未使用的业务模块。

## 接口规范

- API 使用 `/api/v1` 前缀，资源路径使用小写复数，JSON 字段用 snake_case。使用 Pydantic 定义输入和输出，并维护 OpenAPI。
- 使用标准 HTTP 状态码。应用层错误采用 `{"detail":{"code":"stable_code","message":"面向用户的说明"}}`，框架的请求校验错误保留 FastAPI 422 结构。
- 长列表需要显式分页，稳定排序并限制页大小。可重试写入应定义事务边界和幂等语义。

## 安全要求

- 真实密钥只写后端环境变量或本机忽略的 `.env`，不得进入 Git、前端环境变量、响应、日志、测试样例和文档。提交前核对暂存差异。
- API 对输入做服务端校验。上传原件前校验大小、内容和存储范围，存储路径由服务端确定。把论文内容视作不可信输入。
- 供应商端点由后端配置。外部调用设置超时，限制传输数据，处理限流和失败并脱敏。公开部署前补齐认证、授权、限流与 HTTPS。

## 测试与文档

- 新功能覆盖正常、边界和失败路径。测试使用临时目录、临时数据库和受控外部依赖。测试禁止使用真实凭据。
- 后端运行 `python -m pytest` 与 `python -m ruff check .`，前端运行 `npm run build`。接口变动同时更新 API 文档，存储变动更新数据库文档。
- 每个阶段更新 README 和受影响的设计、测试或用户文档，记录实际验证结果和已知限制。
- 每个开发阶段通过验收后，核对暂存内容并提交、推送到项目的 GitHub 远程仓库。同步后校验远程提交。
