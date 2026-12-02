# S-01 学生注册

史诗 E1 · 状态 done（按实际合入和验收回填） · 吴文泉

**作为访客，我希望用用户名、昵称和密码创建普通学生账号，以便用新账号进入校园闲置系统。**

- 需求：[FR-01](../../planning-artifacts/PRD.md#fr-01-学生注册)
- 架构：[ADR-002](../../planning-artifacts/architecture.md#adr-002-复用会话默认-user-和显式表单字段)
- 实现：[accounts/forms.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/forms.py)
- 交付证据：[PR #2](https://github.com/ruoshuijun/fzu-campus-market/pull/2)

## 验收

1. 有效注册返回登录页，随后能用该账号登录。
2. 重复用户名、密码不一致、弱密码都不能创建账号，额外的管理员字段不能提权。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/tests.py#L10)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/tests.py#L82)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
