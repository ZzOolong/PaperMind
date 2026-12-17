# PaperMind 数据库设计说明书

版本 0.3.0 · 文献管理与 PDF 阅读

SQLite 由 `PAPERMIND_DATA_DIR` 配置。Alembic 修订 `0001` 建立账户和文献核心表，`0002` 增加分类、题录及阅读字段。通过 `python -m alembic upgrade head` 初始化或升级。

| 表 | 字段与关系 | 主要约束与索引 |
| --- | --- | --- |
| `users` | id、email、password_hash、created_at、updated_at | 归一化邮箱唯一，账户 ID 不复用，密码保存为 Argon2id 哈希 |
| `papers` | id、user_id、title、authors、abstract、doi、publication_year、created_at、updated_at | 外键关联 users，同一用户的规范化 DOI 在存在时唯一 |
| `documents` | id、user_id、paper_id、storage_key、sha256、parse_status、parse_error、page_count、last_page | 按用户及文献 ID 关联 papers，存储键全局唯一，文件哈希按用户去重，默认读到第 1 页 |
| `chunks` | id、user_id、document_id、page_number、ordinal、text、parser_version | 按用户及文件 ID 关联 documents，同一文件和解析版本的分块序号唯一 |
| `index_jobs` | id、user_id、document_id、index_version、status、attempts、last_error_code、created_at、updated_at | 按用户及文件 ID 关联 documents，文件和索引版本去重，按用户、状态和更新时间建立索引 |
| `folders`、`tags` | id、user_id、name | 分类名称在各自表内按账户唯一 |
| `paper_folders` | user_id、paper_id、folder_id | 每篇文献至多归属一个文件夹，复合外键要求归属一致 |
| `paper_tags` | user_id、paper_id、tag_id | 多对多关联，复合外键要求归属一致 |
| `document_analyses` | id、user_id、document_id、status、provider、model、result、error_code、created_at、finished_at | `0003` 新增，按用户及文件关联，支持历史查询。部分唯一索引限制每份文件同时只有一个分析任务。 |
| `chat_sessions`、`chat_turns` | 账户、文献范围、问题、答案和引用快照 | `0004` 新增。每轮在同一事务中写入。ChromaDB 索引根据 SQLite 现有页文本及切片规则重建。 |
| `comparisons` | 账户、模型、分析版本、原文事实和归纳 JSON | `0005` 新增，保存对比时的快照 |
| `reading_notes`、`reading_note_tags` | 账户、论文、笔记正文、可选页码、收藏和标签关系 | `0005` 新增，复合外键校验笔记、论文和标签归属 |

应用使用 JWT 主体对应的数据库账户计算用户范围。私有记录查询必须同时限制资源标识与 `user_id`。复合外键保证子记录和父记录归属一致。SQLite 连接开启外键约束，删除父记录时级联删除关联行。请求结束关闭 Session，未提交的事务由 Session 回滚，写入用例显式提交。

页码从 1 开始，分块序号与重试次数从 0 开始。每个有文本的 PDF 页面生成一条分块，空白页不生成分块，后续页保留原始页码。时间戳由 SQLite 以 UTC 生成。PDF 存储键是服务端生成的随机文件标识，在文献接口中省略。备份应同时包含 SQLite 和原始 PDF。

`python -m alembic check` 检查当前库与 ORM 定义。`0002` 回退会移除本阶段分类和新字段，保留 `0001` 已有的文献、文件与分块。回退应先备份。
