# S-10 预订到期释放

史诗 E3 · 状态 done（按实际合入和验收回填） · 成员三

**作为买家或运维成员，我希望回收过期占用并允许重新预订，以便避免过期占用阻塞后续买家。**

- 需求：[FR-10](../../planning-artifacts/PRD.md#fr-10-预订到期释放)
- 架构：[ADR-004](../../planning-artifacts/architecture.md#adr-004-锁内确认到期并让重试只影响目标记录)
- 实现：[bookings/management/commands/run_expiry_worker.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/management/commands/run_expiry_worker.py)
- 交付证据：[PR #3](https://github.com/ruoshuijun/fzu-campus-market/pull/3)

## 验收

1. 到期边界为 now >= expires_at；回收命令可重复运行，已结束记录不复活。
2. 停跑 worker 后，已过期占用仍可从详情页重新预订，服务在锁内释放旧记录。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L425)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/bookings/tests.py#L609)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
