# S-12 本地运行和演示

史诗 E4 · 状态 done（按实际合入和验收回填） · 徐子军

**作为开发或验收人员，我希望启动网站并使用演示账号走通主流程，以便复现最终交付结果。**

- 需求：[FR-12](../../planning-artifacts/PRD.md#fr-12-本地运行和演示)
- 架构：[ADR-005](../../planning-artifacts/architecture.md#adr-005-个人-sqlite-与-postgresql-并发验收)
- 实现：[README.md](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/README.md)
- 交付证据：[PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)

## 验收

1. 空库可迁移，重复导入演示数据不重置已有账号密码或已处理的物品。
2. 能走通注册、发布、搜索、预订、取消重订、买卖双方确认，CI 和浏览器验收留存。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/tests/test_market_flow.py#L75)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
