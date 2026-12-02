# S-07 单件预订与重试

史诗 E3 · 状态 done（按实际合入和验收回填） · 吴祚真

**作为预订一件可用的他人闲置物品，我希望预订一件可预订的非本人松置物品，以便在交接前持有唯一的预订。**

- 需求：[FR-07](../../planning-artifacts/PRD.md#fr-07-单件预订与重试)
- 架构：[ADR-003](../../planning-artifacts/architecture.md#adr-003-公共状态机事务与数据库唯一约束)
- 实现：[bookings/services.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/services.py)
- 交付证据：[PR #1](https://github.com/ruoshuijun/fzu-campus-market/pull/1)

## 验收

1. 首次成功返回 201，物品 RESERVED，并发请求时数据库仅一条 ACTIVE。
2. 同买家同 key 重试返回原记录及 200，换物品重用 key 返回 409，自买被拒绝。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L132)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L691)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
