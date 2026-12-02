# S-04 浏览和搜索物品

史诗 E2 · 状态 done（按实际合入和验收回填） · 蔡郑湘原分工，徐子军在整合时补齐

**作为校园浏览者，我希望按名称、分类和校区查找物品，以便快速定位想预订的物品。**

- 需求：[FR-04](../../planning-artifacts/PRD.md#fr-04-浏览和搜索物品)
- 架构：[ADR-001](../../planning-artifacts/architecture.md#adr-001-共用-django-项目和接口)
- 实现：[items/views.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/views.py)
- 交付证据：[PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)

## 验收

1. 组合过滤后每页最多 20 条，第二页仍保留筛选条件。
2. 公开列表不出现已完成、下架或隐藏物品；已完成详情可见，隐藏或下架详情返回 404。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/tests.py#L144)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/tests.py#L153)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
