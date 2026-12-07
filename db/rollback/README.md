# 数据库结构回滚说明

本目录用于存放**结构变更**的回滚脚本（不含数据回滚）。约定：

1. 已执行的脚本不再修改；结构变更追加 `11_xxx.sql`、`12_xxx.sql`。
2. 每个变更脚本配一个 `rollback/11_xxx_rollback.sql`，只撤销结构。
3. 回滚前先备份：

```powershell
.\tasks.cmd backup
```

4. 数据回滚请使用备份恢复，不要在业务库上手工删表。
5. 当前基线为 `SchemaVersion = 8`；`00_database.sql` 可重复执行，其他脚本均使用
   `IF OBJECT_ID(...) IS NULL` / `CREATE OR ALTER` 保证幂等。
