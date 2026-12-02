# S-05 发布闲置物品

史诗 E2 · 状态 done（按实际合入和验收回填） · 蔡郑湘原分工，徐子军在整合时补齐

**作为登录卖家，我希望填写名称、描述、金额和交接信息发布，以便让其他买家在列表发现该物品。**

- 需求：[FR-05](../../planning-artifacts/PRD.md#fr-05-发布闲置物品)
- 架构：[ADR-001](../../planning-artifacts/architecture.md#adr-001-共用-django-项目和接口)
- 实现：[items/forms.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/forms.py)
- 交付证据：[PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)

## 验收

1. 有效提交创建 AVAILABLE 记录，卖家来自当前登录会话，12.30 元精确保存。
2. 超长内容、非法分类或超出金额精度的表单显示错误且不创建物品，客户端不能指定卖家和状态。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/tests.py#L44)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/items/tests.py#L54)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
