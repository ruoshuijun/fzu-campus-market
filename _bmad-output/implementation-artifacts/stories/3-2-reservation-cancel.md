# S-08 查看和取消预订

史诗 E3 · 状态 done（按实际合入和验收回填） · 成员三

**作为买家，我希望查看并取消自己的有效预订，以便释放无法完成交接的物品。**

- 需求：[FR-08](../../planning-artifacts/PRD.md#fr-08-查看和取消预订)
- 架构：[ADR-003](../../planning-artifacts/architecture.md#adr-003-公共状态机事务与数据库唯一约束)
- 实现：[bookings/views.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/views.py)
- 交付证据：[PR #3](https://github.com/ruoshuijun/fzu-campus-market/pull/3)

## 验收

1. 买家页面只列本人记录，取消后预订 CANCELLED、物品 AVAILABLE。
2. 他人取消无副作用，重复取消不会释放随后另一位买家的新预订。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L219)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L574)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
