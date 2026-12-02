# S-06 编辑和上下架

史诗 E2 · 状态 done（按实际合入和验收回填） · 蔡郑湘原分工，徐子军在整合时补齐

**作为物主，我希望在我的发布管理自己的物品，以便控制正在出售的物品和状态。**

- 需求：[FR-06](../../planning-artifacts/PRD.md#fr-06-编辑和上下架)
- 架构：[ADR-003](../../planning-artifacts/architecture.md#adr-003-公共状态机事务与数据库唯一约束)
- 实现：[items/views.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/views.py)
- 交付证据：[PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)

## 验收

1. 物主可修改 AVAILABLE 物品、下架并重新上架，其他人访问写入口返回 404。
2. 有效预订时编辑、下架返回 409；占用到期后可在同一请求释放并编辑或下架。
3. PostgreSQL 下架与预订并发时只能有一个操作成功。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/tests.py#L66)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/tests.py#L177)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
