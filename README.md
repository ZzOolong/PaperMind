# PaperMind

AI 驱动的智能学术文献管理与分析平台。0.3.0 提供账户认证、私有文献库、PDF 导入与逐页解析、题录编辑、文件夹和标签，以及保存阅读进度的在线阅读器。

| 目录 | 内容 |
| --- | --- |
| `frontend/` | Vue 3、TypeScript 和 Vite 前端 |
| `backend/` | FastAPI、SQLite 和 Alembic 工程，含后端 AI 适配器接口 |
| `docs/` | 需求、设计、接口、测试与用户文档 |

## 本地启动

建议使用 Python 3.12 和 Node.js 22.13 或更新版本。在项目根目录用两个终端分别执行。Windows PowerShell 可在以下命令中使用 `npm.cmd` 替代 `npm`，无需改执行策略。

**后端**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Ubuntu/macOS 用 `.venv/bin/python` 替换 `.\.venv\Scripts\python.exe`。已有项目更新后同样执行依赖安装和 `alembic upgrade head`。PyMuPDF 和 ChromaDB 随后端依赖安装。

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

### 论文对比、笔记与导出

升级至 `0005` 后，在「文献对比」选择 2 至 5 篇已完成 AI 分析的论文，查看原文事实和归纳并导出 Markdown。可从文献库创建阅读笔记，也可在阅读器打开「本页笔记」。笔记导出为 Markdown，文献对比页可导出所选题录的 BibTeX。Mock 可独立演示，外部 LLM 配置沿用 AI 分析。

### 论文问答

更新后端依赖并执行 `alembic upgrade head`，升级到 `0004`。在「研究助手」选择已解析的论文并创建会话，第一次提问会为该会话涉及的论文建立本地 ChromaDB 索引。LLM 与 Embedding 均设为 `mock` 时，可离线演示关键词检索和原文摘录。使用外部模型时分别配置两个 Provider，外部 Embedding 会接收论文文本切片，外部 LLM 会接收问题和匹配的原文片段。

### AI 论文分析

从第三阶段升级时，在 `backend` 执行 `alembic upgrade head`，数据库将升级到 `0003`。默认使用 `PAPERMIND_LLM_PROVIDER=mock`，可在文献库用已提取文本的 PDF 完成离线演示。

使用外部模型时，在服务端 `.env` 设置 `PAPERMIND_LLM_PROVIDER=openai-compatible` 以及对应的 `PAPERMIND_LLM_BASE_URL`、`PAPERMIND_LLM_API_KEY`、`PAPERMIND_LLM_MODEL`，然后重启后端。Base URL 应包含供应商要求的路径前缀（例如 `/v1`）。外部模式会发送逐段论文文本，模型密钥仅保存在后端。Embedding 有独立的 `PAPERMIND_EMBEDDING_PROVIDER` 和对应的三项配置。AI HTTP 代理可用 `PAPERMIND_AI_PROXY_URL` 单独设置。

登录和 Bearer 认证需要 JWT 签名密钥。将根目录 `.env.example` 复制为 `.env`，用 `python -c "import secrets; print(secrets.token_urlsafe(48))"` 生成随机值，再填入 `PAPERMIND_JWT_SECRET`。跨源访问可用 `PAPERMIND_CORS_ORIGINS` 配置；默认允许本地 Vite 地址。真实密钥只由后端读取，禁止提交。账户调用方法见 [API 接口文档](docs/api.md)。

PDF 默认上限为 25 MiB、500 页，可通过 `PAPERMIND_PDF_MAX_BYTES` 与 `PAPERMIND_PDF_MAX_PAGES` 调整。部署有反向代理时，应同步配置请求体上限和上传超时。扫描件可以阅读，当前没有 OCR。

在 backend 目录用虚拟环境里的 Python 执行 `python -m pytest`、`python -m ruff check .`。在 frontend 目录执行 `npm test`、`npm run build`，检查路由、请求处理和生产构建。

## 项目文档

- [开发规范](AGENTS.md)
- [需求规格说明书](docs/requirements.md)
- [总体设计说明书](docs/architecture.md)
- [数据库设计说明书](docs/database.md)
- [API 接口文档](docs/api.md)
- [测试计划](docs/test-plan.md)
- [用户手册](docs/user-guide.md)
