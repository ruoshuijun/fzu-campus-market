# S-11 管理员隐藏与审计

史诗 E4 · 状态 done（按实际合入和验收回填） · 徐子军

**作为管理员，我希望填写原因并隐藏违规物品，以便同时结束有效占用并保留记录。**

- 需求：[FR-11](../../planning-artifacts/PRD.md#fr-11-管理员隐藏与审计)
- 架构：[ADR-006](../../planning-artifacts/architecture.md#adr-006-隐藏与审计一并提交)
- 实现：[moderation/services.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/moderation/services.py)
- 交付证据：[PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)

## 验收

1. 管理员操作后公开详情返回 404，相关 ACTIVE 预订置 VOID，保存管理原因及操作人。
2. 普通学生提交被拒绝，已完成交易不能隐藏，重复隐藏不会新增审计。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/tests/test_market_flow.py#L121)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
