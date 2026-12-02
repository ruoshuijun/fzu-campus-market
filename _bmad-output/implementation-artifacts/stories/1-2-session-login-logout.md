# S-02 登录与退出

史诗 E1 · 状态 done（按实际合入和验收回填） · 吴文泉

**作为已注册学生，我希望用会话登录，并安全退出，以便使用个人页面而不泄露登录态。**

- 需求：[FR-02](../../planning-artifacts/PRD.md#fr-02-登录与退出)
- 架构：[ADR-002](../../planning-artifacts/architecture.md#adr-002-复用会话默认-user-和显式表单字段)
- 实现：[accounts/urls.py](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/urls.py)
- 交付证据：[PR #2](https://github.com/ruoshuijun/fzu-campus-market/pull/2)

## 验收

1. 正确凭据登录，错误凭据保持访客身份；站内 next 可用，站外 next 被拒绝。
2. GET 无法退出，不带 CSRF 的 POST 被拒绝，正确退出后受保护页面要求重新登录。

## 已执行的验证

[对应测试](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/tests.py#L114)与[补充用例](https://github.com/ruoshuijun/fzu-campus-market/blob/65c4243ff0ea78f4d7174496a3bac3268640630d/accounts/tests.py#L206)。最终结果见 [PostgreSQL 主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)。
