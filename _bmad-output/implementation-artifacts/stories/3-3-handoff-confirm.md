# S-09 双方确认交接

史诗 E3 · 状态 done（按实际合入和验收回填） · 成员三

**作为买卖双方，我希望分别确认完成交接，以便让成交状态在双方页面保持一致。**

- 需求：[FR-09](../../planning-artifacts/PRD.md#fr-09-双方确认交接)
- 架构：[ADR-004](../../planning-artifacts/architecture.md#adr-004-锁内确认到期并让重试只影响目标记录)
- 实现：[bookings/services.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/services.py)
- 交付证据：[PR #3](https://github.com/ruoshuijun/fzu-campus-market/pull/3)

## 验收

1. 第一方确认后预订仍是 ACTIVE、到期时间不变，第二方确认后物品和预订都完成。
2. 第三方或过期记录不能确认；锁等待跨过到期边界的第二次确认返回冲突并释放物品。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L300)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L369)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
