# 史诗和用户故事

原模块边界来自 [开工指南](../../docs/开始开发.md)。此处将已有任务按最终验收标准回填为 **4 个史诗、12 条用户故事**。故事按 [PRD](PRD.md) 编号，[冲刺状态](../implementation-artifacts/sprint-status.yaml) 指向实际合入的证据。

| 史诗 | 名称 | 工作范围 | 故事 |
|---|---|---|---|
| E1 | 学生账号 | 注册、登录和账户资料 | S-01～S-03 |
| E2 | 物品流转 | 公开浏览、发布及上下架 | S-04～S-06 |
| E3 | 预订和交接 | 唯一占用、取消、确认和到期释放 | S-07～S-10 |
| E4 | 审核和交付 | 管理员审核、可复现运行和整合验收 | S-11～S-12 |

| 故事 | 需求 | 负责范围 / 实际交付 | 验收路径 |
|---|---|---|---|
| [S-01 学生注册](../implementation-artifacts/stories/1-1-student-registration.md) | FR-01 | 吴文泉 | [追溯表](traceability.md#功能追溯) |
| [S-02 登录与退出](../implementation-artifacts/stories/1-2-session-login-logout.md) | FR-02 | 吴文泉 | [追溯表](traceability.md#功能追溯) |
| [S-03 管理个人昵称](../implementation-artifacts/stories/1-3-profile-nickname.md) | FR-03 | 吴文泉 | [追溯表](traceability.md#功能追溯) |
| [S-04 浏览和搜索物品](../implementation-artifacts/stories/2-1-listing-search.md) | FR-04 | 蔡郑湘原分工，徐子军在整合时补齐 | [追溯表](traceability.md#功能追溯) |
| [S-05 发布闲置物品](../implementation-artifacts/stories/2-2-listing-publish.md) | FR-05 | 蔡郑湘原分工，徐子军在整合时补齐 | [追溯表](traceability.md#功能追溯) |
| [S-06 编辑和上下架](../implementation-artifacts/stories/2-3-listing-edit-shelf.md) | FR-06 | 蔡郑湘原分工，徐子军在整合时补齐 | [追溯表](traceability.md#功能追溯) |
| [S-07 单件预订与重试](../implementation-artifacts/stories/3-1-reservation-create.md) | FR-07 | 吴祚真 | [追溯表](traceability.md#功能追溯) |
| [S-08 查看和取消预订](../implementation-artifacts/stories/3-2-reservation-cancel.md) | FR-08 | 吴祚真 | [追溯表](traceability.md#功能追溯) |
| [S-09 双方确认交接](../implementation-artifacts/stories/3-3-handoff-confirm.md) | FR-09 | 吴祚真 | [追溯表](traceability.md#功能追溯) |
| [S-10 预订到期释放](../implementation-artifacts/stories/3-4-reservation-expiry.md) | FR-10 | 吴祚真 | [追溯表](traceability.md#功能追溯) |
| [S-11 管理员隐藏与审计](../implementation-artifacts/stories/4-1-moderation-hide.md) | FR-11 | 徐子军 | [追溯表](traceability.md#功能追溯) |
| [S-12 本地运行和演示](../implementation-artifacts/stories/4-2-integrated-delivery.md) | FR-12 | 徐子军 | [追溯表](traceability.md#功能追溯) |

依赖顺序：公共数据和登录先到位，物品与预订可使用演示数据并行开发，最后通过卖家中心、买家中心和管理台进行跨模块验收。实际分批交付和缺件补齐过程见 [敏捷执行记录](../../docs/敏捷执行.md)。
