# S-03 管理个人昵称

史诗 E1 · 状态 done（按实际合入和验收回填） · 成员一

**作为登录学生，我希望修改自己的昵称，以便以正确昵称展示发布者。**

- 需求：[FR-03](../../planning-artifacts/PRD.md#fr-03-管理个人昵称)
- 架构：[ADR-002](../../planning-artifacts/architecture.md#adr-002-复用会话默认-user-和显式表单字段)
- 实现：[accounts/views.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/views.py)
- 交付证据：[PR #2](https://github.com/ruoshuijun/fzu-campus-market/pull/2)

## 验收

1. 访客访问资料编辑需要登录。
2. 昵称最长 30 字，修改成功，提交 username 或权限字段不改变对应数据。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/tests.py#L146)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/tests.py#L159)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
