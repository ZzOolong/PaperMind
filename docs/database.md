# PaperMind 数据库设计说明书

版本 0.2.0 · 后端第一阶段

SQLite 默认位于 `backend/data/papermind.sqlite3`。Alembic 修订 `0001` 建立下表。通过 `python -m alembic upgrade head` 初始化，应用启动时建立引擎并按请求提供 Session。

| 表 | 字段与关系 | 主要约束与索引 |
| --- | --- | --- |
| `users` | id、email、password_hash、created_at、updated_at | 归一化邮箱唯一，账户 ID 不复用，密码保存为 Argon2id 哈希 |
| `papers` | id、user_id、title、doi、publication_year、created_at、updated_at | 外键关联 users，同一用户的规范化 DOI 在存在时唯一 |
| `documents` | id、user_id、paper_id、storage_key、sha256、parse_status | 按用户及文献 ID 关联 papers，存储键全局唯一，文件哈希按用户去重 |
| `chunks` | id、user_id、document_id、page_number、ordinal、text、parser_version | 按用户及文件 ID 关联 documents，同一文件和解析版本的分块序号唯一 |
| `index_jobs` | id、user_id、document_id、index_version、status、attempts、last_error_code、created_at、updated_at | 按用户及文件 ID 关联 documents，文件和索引版本去重，按用户、状态和更新时间建立索引 |

应用使用 JWT 主体对应的数据库账户计算用户范围。私有记录查询必须同时限制资源标识与 `user_id`。复合外键保证子记录和父记录归属一致。SQLite 连接开启外键约束，删除父记录时级联删除关联行。请求结束关闭 Session，未提交的事务由 Session 回滚，写入用例显式提交。

页码从 1 开始，分块序号与重试次数从 0 开始。时间戳由 SQLite 以 UTC 生成。后续由入库用例负责 DOI 和文件哈希的规范化。原始 PDF 计划按存储键保存，ChromaDB 计划保存可按分块 ID 重建的向量索引。

`python -m alembic check` 检查当前库与 ORM 定义。首次迁移的 `downgrade base` 会移除全部核心表与其中的数据，回退应先备份。
