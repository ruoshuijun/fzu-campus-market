# 人机决策日志

整理日期为 2026-12-02。共 **19 条**。D-01～D-05 是小组长徐子军实际改变了 AI 的推荐、原方案或交付范围的记录。D-06～D-19 是成员开发记录、代码和执行日志证实的技术取舍，其中有实现修正，但证据未指明是由人还是工具最先提出，因此不额外计入这 5 条。对话只做摘要，公开仓库不附原始私人对话。课程复核需要时由徐子军在原会话中展示。

## 徐子军明确调整的 5 条

| 编号与发生阶段 | AI 的建议或原计划 | 人的决定与依据 | 结果和验证 |
|---|---|---|---|
| D-01 · 立项 | 比较选题后首推社团物资借用系统，校园闲置是备选之一。 | 徐子军明确选福大校园闲置物品预订系统。围绕学生转让和线下面交收敛，不按社团资产审批设计。 | 将风险案例定为一件物品不能被两人同时预订。见 [产品简报](_bmad-output/planning-artifacts/product-brief.md)及 [S-07](_bmad-output/implementation-artifacts/stories/3-1-reservation-create.md)。 |
| D-02 · 开工准备 | 首轮方案交付了分散的设计、实验、协作模板及多份规划文件。 | 徐子军指出文档过多、很难直接开始，要求聚焦开发环境、各人任务和如何整合，并授权用可运行底座替换旧材料。 | 开发期只保留共同规则与个人入口，后来再按证据汇编课程材料。[公共基础提交](https://github.com/ruoshuijun/fzu-campus-market/commit/83dbbb0978bb880c221020193f4e4dd451d0a7ba)、[开工指南](docs/开始开发.md)。 |
| D-03 · 四人拆分 | 初始任务表把账号和公开浏览分给吴文泉，把预订和双方确认分在不同岗位。 | 徐子军担心四个 AI 分开实现后互相等待，要求每人能独立开工、徐子军统一对接，并确认实施调整后的方案。 | 浏览与物品管理收归 items，预订及双方确认统一到 bookings。徐子军先提供公共模型、演示数据和模板挂接点。见 [ADR-001](_bmad-output/planning-artifacts/architecture.md#adr-001-共用-django-项目和接口)、[公共约定](docs/公共约定.md)和 [整合测试](tests/test_market_flow.py)。 |
| D-04 · 实验准备 | 按 PPT 初版安排，实验 A 与变更注入实验 B 都要做。 | 徐子军转述老师取消 B，并明确要求只执行 A。此记录依据徐子军说明，未补写老师没有提供的变更。 | 只保留规划深度对照以及实测原始证据。[复盘](retrospective.md)记录 A 的指标和运行限制。 |
| D-05 · 集成前 | 原方案是汇合吴文泉、蔡郑湘和吴祚真各自提交的实现，再由徐子军验收。 | 查询远程分支和 PR 后发现没有物品模块提交，发布还是占位。徐子军明确授权按任务书补齐，而不是继续等待或把占位页当完成。 | 徐子军在独立分支补齐物品模块，同时保留账号、预订及到期修复的提交历史。[PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)与 [主分支 CI](https://github.com/ruoshuijun/fzu-campus-market/actions/runs/46780929850)可核对。 |

## 有实现或测试证据的技术决策

| 编号与阶段 | 触发与候选做法 | 实际选择及理由 | 结果和验证 |
|---|---|---|---|
| D-06 · 公共基础 | 分模块各建服务，或者在一个 Django 内拆账号、物品、预订和管理台。 | 共用一个 Django 项目、Session、模板和模型，降低接口协调成本，用模板片段对接买卖双方按钮。 | [ADR-001](_bmad-output/planning-artifacts/architecture.md#adr-001-共用-django-项目和接口)，见 [联合路由](config/urls.py)与 [浏览器联调](docs/敏捷执行.md#最终验收)。 |
| D-07 · 公共基础 | 全员装 PostgreSQL、全程 SQLite 或区分开发与并发验收。 | 本地使用 SQLite，GitHub CI 用 PostgreSQL。前者便于开工，后者验证真实锁竞争。 | [ADR-005](_bmad-output/planning-artifacts/architecture.md#adr-005-个人-sqlite-与-postgresql-并发验收)、[CI 配置](.github/workflows/ci.yml)。 |
| D-08 · 账号模块 | 自定义密码与账户结构，或复用 Django 会话及 User。 | 复用内置认证，资料白名单只允许写昵称。降低密码存储、外站跳转和提权风险。 | [吴文泉开发记录](accounts/开发记录.md)、[账号测试](accounts/tests.py)及 [PR #2](https://github.com/ruoshuijun/fzu-campus-market/pull/2)。 |
| D-09 · 账号验证 | 首轮测试对 Django 的完整错误提示文字做断言，本地化后有两处不一致。 | 改为断言对应字段确实有错误及状态不变。课程验收关注拒绝行为，不把具体翻译写死。 | [吴文泉开发记录](accounts/开发记录.md#验证结果)说明修正；[注册测试](accounts/tests.py)与最终 CI 通过。 |
| D-10 · 发布校验 | 直接接受请求中的卖家和状态，或者使用显式字段并由服务端确定所有权。 | 表单白名单，卖家从当前会话获得，金额用 Decimal，发布初始状态固定 AVAILABLE。 | [发布表单](items/forms.py)、[字段和金额测试](items/tests.py)和 [PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)。 |
| D-11 · 预订竞争 | 仅靠页面按钮防止重复请求，或者让数据库和事务保证唯一。 | 固定先锁物品再锁预订，条件唯一约束兜底。使下架、预订、确认和隐藏也能遵循同一竞争规则。 | [共享锁](core/locking.py)、[数据库约束](core/models.py)、[抢订和下架竞争](items/tests.py)及 [追溯表](_bmad-output/planning-artifacts/traceability.md#质量追溯)。 |
| D-12 · 幂等与写入异常 | 同一请求重试再创建，或用买家和请求标识复用原记录。 | 选择复用，同 key 换物品报 409。新增遇唯一约束异常时在内层保存点处理，保证外层事务可继续检查。 | [吴祚真开发记录](bookings/开发记录.md#关键取舍)、[预订服务](bookings/services.py)、[预订测试](bookings/tests.py)。 |
| D-13 · 第一次并发验证 | CI 用 100 条同时连接，打到 PostgreSQL 默认连接上限。 | CI 每轮仍覆盖 100 位买家，最多 24 个并发连接分批；吴祚真另报告扩容后 100 条同步连接环境。 | [测试调整提交 b3626ab](https://github.com/ruoshuijun/fzu-campus-market/commit/b3626ab)、[吴祚真开发记录](bookings/开发记录.md)。初次连接失败未伪装成业务失败。 |
| D-14 · worker 与集成测试事务 | 每轮都清除旧连接时，可能破坏已有外层事务。 | 仅在非事务块内关闭旧连接。保持独立 worker 可清理连接，嵌套运行时保留外层。 | [修复提交 926a833](https://github.com/ruoshuijun/fzu-campus-market/commit/926a833)和 [PR #1](https://github.com/ruoshuijun/fzu-campus-market/pull/1)。 |
| D-15 · 到期边界修正 | 写操作在等待锁前取时钟，请求拿到锁时可能已跨过到期边界。 | 在锁内重新取时间并判断 `now >= expires_at`。业务冲突返回正常 Result，让真实到期释放提交。 | [PR #3](https://github.com/ruoshuijun/fzu-campus-market/pull/3)，新增抢订、取消与第二次确认等待锁跨期验证。 |
| D-16 · 历史请求修正 | 重放取消旧预订时，共享到期处理可能作用于后来买家持有的记录。 | 先锁定并校验目标记录。在历史终态复用原结果，不让旧请求回收别人后来得到的占用。 | [PR #3](https://github.com/ruoshuijun/fzu-campus-market/pull/3)，[重复取消测试](bookings/tests.py)。 |
| D-17 · worker 停止时恢复 | 详情只识别 RESERVED 枚举，会在后台任务停跑时阻塞已到期物品。 | 展示时判断实际到期时间，允许已过期占用出现重订入口。写入时仍在事务内回收和重订。 | [PR #3](https://github.com/ruoshuijun/fzu-campus-market/pull/3)，[详情重订用例](bookings/tests.py)。 |
| D-18 · 管理员联动 | 只在公开列表屏蔽物品、硬删除，或者更新状态并联动预订及审计。 | 一个事务内隐藏、把有效预订置 VOID、记录处理原因。保留历史，禁止之后确认。 | [ADR-006](_bmad-output/planning-artifacts/architecture.md#adr-006-隐藏与审计一并提交)、[端到端联动](tests/test_market_flow.py)和 [PR #4](https://github.com/ruoshuijun/fzu-campus-market/pull/4)。 |
| D-19 · 实验 A 执行 | 独立 Codex 会话试图直接读写副本，终端被执行策略拒绝。 | 经徐子军授权后，对两组统一传入相同必要源码选段与对应需求输入，由操作者接收结构化代码、应用并评审。原生 BMAD 多角色执行的限制在报告中披露。 | 两组各 8 项共同验收通过。原始实测与限制见 [实验 A 复盘](retrospective.md)及 [证据](docs/experiment-a/evidence/)。 |
