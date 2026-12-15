# PaperMind API 接口文档

版本 0.2.0 · 后端第一阶段

开发地址为 `http://127.0.0.1:8000`。API 前缀为 `/api/v1`。交互式文档位于 `/docs`，接口规范位于 `/openapi.json`。

## 接口一览

| 方法与路径 | 认证 | 成功响应 |
| --- | --- | --- |
| `GET /api/v1/health` | 无 | 200，`{"status":"ok"}` |
| `POST /api/v1/auth/register` | 无 | 201，用户的 `id` 和 `email` |
| `POST /api/v1/auth/login` | 无 | 200，`access_token` 和 `token_type` |
| `GET /api/v1/auth/me` | Bearer | 200，当前用户的 `id` 和 `email` |
| `GET /api/v1/papers/{paper_id}` | Bearer | 200，文献的 `id`、`title`、`doi` 和 `publication_year` |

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

`paper_id` 为正整数。后端同时使用文献 ID 和已认证用户 ID 查询题录。无记录或记录归属其他用户时，均返回 404 和 `paper_not_found`。当前版本提供题录只读详情，用于验证所有权边界。文件、分块和索引任务保留数据库模型，相关端点随业务实现。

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
| 422 | 参数校验详情数组 | JSON 或字段校验失败，保留 `loc`、`msg` 和 `type`，省略输入值和上下文。 |
| 500 | `internal_error` | 服务端处理失败。 |
| 503 | `auth_not_configured` | 签发或验证令牌时，服务缺少 JWT 签名密钥。 |

跨源调用通过 `PAPERMIND_CORS_ORIGINS` 的 JSON 数组配置允许的来源。浏览器使用 Bearer 请求头，同源 Vite 代理可继续直接使用。
