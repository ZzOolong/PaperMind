# PaperMind

AI 驱动的智能学术文献管理与分析平台。当前版本包含账户认证、数据库迁移和受用户权限保护的文献详情接口。前端提供真实登录注册、研究工作台、六个模块页面以及连接状态检查。

| 目录 | 内容 |
| --- | --- |
| `frontend/` | Vue 3、TypeScript 和 Vite 前端 |
| `backend/` | FastAPI、SQLite 和 Alembic 工程，含后端 AI 适配器接口 |
| `docs/` | 需求、设计、接口、测试与用户文档 |

## 本地启动

建议使用 Python 3.12 和 Node.js 22.12+（22.x LTS）。在项目根目录用两个终端分别执行。Windows PowerShell 可在以下命令中使用 `npm.cmd` 替代 `npm`，无需改执行策略。

**后端**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Ubuntu/macOS 用 `.venv/bin/python` 替换 `.\.venv\Scripts\python.exe`。初始迁移建立用户、文献、文件、分块和索引任务表。健康检查无需数据库连接。后续开发文献处理时用 `pip install -e ".[dev,literature]"` 安装 ChromaDB 和 PyMuPDF。

**前端**

```powershell
cd frontend
npm ci
npm run dev
```

- 前端工作台 [http://127.0.0.1:5173](http://127.0.0.1:5173)，未登录时跳转到登录页
- 独立连接诊断 [http://127.0.0.1:5173/status](http://127.0.0.1:5173/status)
- FastAPI 文档 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- 健康检查 [http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health)

Vite 从同源 `/api` 代理到后端。若后端端口变动，请在启动 Vite 的终端设置 `PAPERMIND_API_PROXY`。生产静态托管需要配置同源 API 反向代理。

## 配置与测试

登录和 Bearer 认证需要 JWT 签名密钥。将根目录 `.env.example` 复制为 `.env`，用 `python -c "import secrets; print(secrets.token_urlsafe(48))"` 生成随机值，再填入 `PAPERMIND_JWT_SECRET`。跨源访问可用 `PAPERMIND_CORS_ORIGINS` 配置；默认允许本地 Vite 地址。真实密钥只由后端读取，禁止提交。账户调用方法见 [API 接口文档](docs/api.md)。

在 backend 目录用虚拟环境里的 Python 执行 `python -m pytest`、`python -m ruff check .`。在 frontend 目录执行 `npm test`、`npm run build`，检查路由、请求处理和生产构建。

## 项目文档

- [开发规范](AGENTS.md)
- [需求规格说明书](docs/requirements.md)
- [总体设计说明书](docs/architecture.md)
- [数据库设计说明书](docs/database.md)
- [API 接口文档](docs/api.md)
- [测试计划](docs/test-plan.md)
- [用户手册](docs/user-guide.md)
