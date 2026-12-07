# ADR 0001：不使用 ORM 建表

## 背景

课程设计需要演示 23 张表、8 视图、8 函数、24 过程、7 触发器与 RLS。若用 SQLAlchemy ORM 声明模型，模型与 `db/*.sql` 会形成两套事实源，容易出现“迁移脚本改了、模型没改”的漂移。

## 决策

- 表结构唯一事实源：`db/00_database.sql` ~ `db/08_seed_base.sql`。
- Python 侧只用 SQLAlchemy Core 的 `create_engine`/`text()` 做连接池、参数化查询与过程调用。
- 写路径优先调用存储过程；通用 CRUD 使用参数化 SQL。
- 不使用 Alembic 等迁移框架；变更追加编号脚本，结构脚本可重复执行。

## 后果

- 好处：数据库对象可独立交付、可在 SSMS/sqlcmd 演示；过程与索引调试直接。
- 代价：没有 ORM 的类型提示与关系导航；需要在 repository 层手写映射。
- 约束：任何表结构变更必须同时更新 `docs/03-数据库对象手册.md` 与 `SchemaVersion`。
