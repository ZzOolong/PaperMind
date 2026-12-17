# PaperMind API 接口文档

版本 0.3.0 · 文献管理与 PDF 阅读

开发地址为 `http://127.0.0.1:8000`。API 前缀为 `/api/v1`。交互式文档位于 `/docs`，接口规范位于 `/openapi.json`。

## 论文结构化分析

下列接口均以 `/api/v1/papers/{paper_id}/analyses` 为前缀，要求 Bearer 认证和对该论文的访问权限。

| 方法 | 响应 |
| --- | --- |
| `POST` | 202，创建分析任务和独立的历史记录 |
| `GET` | 200，按 ID 倒序返回最近 20 条，`before_id` 获取更早记录 |
| `GET /{analysis_id}` | 200，返回任务状态和完整结果 |

历史记录返回 `id`、`status`、`provider`、`model`、`created_at`、`finished_at` 和 `error_code`。详情额外返回 `result`，未完成或失败时为空。状态为 `running`、`ready` 或 `failed`。同一 PDF 同时发起第二次分析返回 409。PDF 无文本返回 422，外部模式缺少配置返回 503，越权访问返回 404。

结果包含 `background`、`research_question`、`core_method`、`network_architecture`、`innovations`、`experimental_design`、`experimental_results`、`limitations`。每项为 `"未提及"` 或由 `{"page":2,"quote":"原文引文"}` 组成的数组。页码从 1 开始。

## 多论文对比、阅读笔记与导出

以下路径均位于 `/api/v1`，要求 Bearer 认证。

| 方法与路径 | 用途 |
| --- | --- |
| `POST /comparisons/check` | 传入 2 至 5 个 `paper_ids`，返回缺少已完成分析的论文 ID |
| `POST /comparisons` | 201，保存八维事实矩阵、原文页码和归纳 |
| `GET /comparisons` | 查看历史，可用 `before_id` 分页 |
| `GET /comparisons/{id}` | 查看已保存的对比 |
| `GET /comparisons/{id}/export` | 下载对比 Markdown |
| `GET /notes` | 按 `paper_id`、`favorite`、`tag_id` 筛选，可用 `before_id` 分页 |
| `POST /notes` | 201，创建笔记，接收 `paper_id`、`title`、`content`、可选 `page_number`、`favorite`、`tag_ids` |
| `GET /notes/{id}`、`PUT /notes/{id}`、`DELETE /notes/{id}` | 读取、修改或删除自己的笔记 |
| `GET /notes/export` | 下载 Markdown，使用与笔记列表相同的筛选条件 |
| `POST /exports/bibtex` | 传入 1 至 50 个 `paper_ids` 下载 BibTeX |

对比使用所选论文最新一次已完成分析。缺少分析返回 409，模型引用的事实编号或维度非法返回 502。笔记编辑保留既有论文归属，页码可空且必须位于 PDF 范围内。访问其他账户的资源返回 404。

## 论文问答

以下路径均位于 `/api/v1`，要求 Bearer 认证。

| 方法与路径 | 用途 |
| --- | --- |
| `POST /chat/sessions` | 传入 `paper_ids` 数组，固定该会话的 1 至 10 篇论文范围 |
| `GET /chat/sessions` | 返回会话列表，可通过 `before_id` 查看更早记录 |
| `GET /chat/sessions/{id}` | 返回会话和最近 50 轮，可通过 `before_turn` 查看更早消息 |
| `POST /chat/sessions/{id}/turns` | 传入 `question`，返回答案、是否有足够证据及原文引用 |
| `PUT /papers/{id}/vector-index` | 从 SQLite 原文重新建立索引 |
| `DELETE /papers/{id}/vector-index` | 移除该文献向量索引，后续提问可重新建立 |

每轮引用含 `source_id`、论文标题、`paper_id`、`document_id`、`chunk_id`、`page_number`、引文和原文位置。位置为 SQLite 中页文本的零起点字符偏移，`end` 为不含的结束位置。引用编号只在当前问答轮有效。越权资源返回 404，会话中的文献移除后继续提问返回 409，索引或外部 API 不可用时返回 502 或 503。

## 接口一览

| 方法与路径 | 认证 | 成功响应 |
| --- | --- | --- |
| `GET /api/v1/health` | 无 | 200，`{"status":"ok"}` |
| `POST /api/v1/auth/register` | 无 | 201，用户的 `id` 和 `email` |
| `POST /api/v1/auth/login` | 无 | 200，`access_token` 和 `token_type` |
| `GET /api/v1/auth/me` | Bearer | 200，当前用户的 `id` 和 `email` |
| `GET /api/v1/papers` | Bearer | 200，分页文献列表 |
| `POST /api/v1/papers` | Bearer | 201，新建题录 |
| `POST /api/v1/papers/upload` | Bearer | 201，导入 PDF 后的题录与解析状态 |
| `GET /api/v1/papers/{paper_id}` | Bearer | 200，文献详情、分类和 PDF 状态 |
| `PATCH /api/v1/papers/{paper_id}` | Bearer | 200，更新后的文献详情 |
| `DELETE /api/v1/papers/{paper_id}` | Bearer | 204，删除文件与题录 |
| `GET /api/v1/papers/{paper_id}/pdf` | Bearer | 200，PDF 数据，支持 Range 分段请求 |
| `PUT /api/v1/papers/{paper_id}/progress` | Bearer | 200，文件与更新后的页码 |
| `GET /api/v1/folders`、`GET /api/v1/tags` | Bearer | 200，分类选项 |
| `POST /api/v1/folders`、`POST /api/v1/tags` | Bearer | 201，分类项 |
| `PATCH /api/v1/folders/{item_id}`、`PATCH /api/v1/tags/{item_id}` | Bearer | 200，更新后的分类项 |
| `DELETE /api/v1/folders/{item_id}`、`DELETE /api/v1/tags/{item_id}` | Bearer | 204，分类项和相关关联被删除 |

健康接口检查进程存活，无需打开 SQLite 连接。Vite 代理使用相同路径。

## 注册与登录

两项接口接收 `application/json`，请求体包含 `email` 和 `password`，禁止额外字段。注册密码长度为 12 至 128 个字符。邮箱在保存和查询前按大小写归一化。重复邮箱返回 409。注册返回公开账户字段，客户端随后调用登录取得令牌。

登录示例请求如下。示例使用测试凭据。

```json
{"email":"reader@example.com","password":"a-local-test-password"}
```

```json
{"access_token":"<JWT>","token_type":"bearer"}
```

受保护请求发送 `Authorization: Bearer <JWT>`。访问令牌有效期默认 30 分钟。令牌过期后重新登录。登录响应含 `Cache-Control: no-store`。账户响应省略密码及其哈希。

## 文献详情与访问边界

`paper_id` 为正整数。后端同时使用文献 ID 和已认证用户 ID 查询题录。无记录或记录归属其他用户时，均返回 404 和 `paper_not_found`。

列表查询参数为 `q`、`folder_id`、`tag_id`、`page` 和 `page_size`。搜索匹配标题、作者、摘要和 DOI。默认每页 20 条，单页最多 50 条，按创建时间及 ID 倒序返回 `items`、`total`、`page` 和 `page_size`。

新建题录需要 `title`。`authors`、`abstract`、`doi`、`publication_year`、`folder_id` 可空，`tag_ids` 可传数组。更新只修改提交的字段。传入 `folder_id: null` 或 `tag_ids: []` 清除相应分类。分类新建和改名接收 `{"name":"分类名称"}`，单层文件夹删除后关联题录保留。

### PDF 上传与阅读

上传使用 `multipart/form-data`，文件字段名为 `file`，每次导入一份 PDF 并生成一条题录。默认限制为 25 MiB、500 页。服务器按 PDF 内容校验并在当前账户内按 SHA-256 去重。响应的 `document` 含 `id`、`page_count`、`last_page`、`parse_status`、`parse_error`。物理页码从 1 开始。

上传请求完成解析后返回结果。新导入的状态为 `ready`、`no_text` 或 `failed`。`no_text` 表示未提取到文本，`failed` 的错误码为 `text_limit` 或 `text_extraction_failed`。这两种状态下，已通过格式校验的原始 PDF 仍可阅读。已有记录可能显示 `pending`。

PDF 读取返回 `application/pdf` 并设置 `Cache-Control: private, no-store`。阅读进度接收 `{"page":3}`。页码必须在 PDF 页数范围内。进度保存在文献详情中的 `document.last_page`。

## 响应与错误

成功响应直接返回文档所述 JSON。应用层错误遵循统一结构。

```json
{"detail":{"code":"invalid_credentials","message":"Invalid email, password or bearer token."}}
```

| 状态 | 错误码 | 条件 |
| --- | --- | --- |
| 401 | `invalid_credentials` | 登录凭据错误、令牌缺失或无效、令牌中的账户已不存在。响应带 `WWW-Authenticate: Bearer`。 |
| 404 | `paper_not_found` | 文献不存在或不属于当前用户。 |
| 409 | `email_in_use` | 该邮箱已注册。 |
| 409 | `duplicate_pdf`、`library_duplicate`、`library_conflict` | PDF、DOI 或分类重复，或写入时分类已变化。 |
| 413 | `pdf_too_large`、`http_413` | 文件或上传请求体超过限制。 |
| 415 | `invalid_pdf` | 文件内容无效或无法作为 PDF 打开。 |
| 422 | `encrypted_pdf`、`pdf_page_limit`、`invalid_page` | PDF 有密码、超过页数上限或阅读页码无效。 |
| 404 | `pdf_not_found`、`folder_not_found`、`tag_not_found` | 文件或分类不存在，或资源归属其他账户。 |
| 422 | 参数校验详情数组 | JSON 或字段校验失败，保留 `loc`、`msg` 和 `type`，省略输入值和上下文。 |
| 500 | `internal_error` | 服务端处理失败。 |
| 503 | `auth_not_configured` | 签发或验证令牌时，服务缺少 JWT 签名密钥。 |

跨源调用通过 `PAPERMIND_CORS_ORIGINS` 的 JSON 数组配置允许的来源。浏览器使用 Bearer 请求头，同源 Vite 代理可继续直接使用。
