# 架构与决策记录

2026-12-02 据 [公共约定](../../docs/公共约定.md)、代码历史和 [验收基线](https://github.com/ruoshuijun/fzu-campus-market/commit/65c4243ff0ea78f4d7174496a3bac3268640630d) 汇总。ADR 的备选方案用于说明现实取舍。有人在开发期间明确调整过的方案，另见 [人机决策日志](../../decision-log.md)。

## 模块和数据

浏览器通过 Django 模板和同源表单访问 `accounts`、`items`、`bookings`、`moderation`。Django Session 提供当前身份。业务模块共用 [Listing、Reservation、ModerationLog](../../core/models.py) 和 Django User。预订片段由物品详情、卖家中心引用，页面提交使用 CSRF 与统一的 JSON 响应约定。

| 操作 | 物品状态 | 相应预订状态 |
|---|---|---|
| 发布或重新上架 | AVAILABLE | 无新增 |
| 卖家下架 | OFF_SHELF | 无有效占用 |
| 买家预订成功 | RESERVED | ACTIVE |
| 买家取消或预订到期 | AVAILABLE | CANCELLED 或 EXPIRED |
| 买卖双方均确认 | COMPLETED | COMPLETED |
| 管理员隐藏 | HIDDEN | 仍有效的记录置 VOID |

### ADR-001 共用 Django 项目和接口

采用一个 Django 项目、同一模板底座和四个应用。通过模板片段在详情页挂接预订按钮，在卖家中心挂接确认入口。备选是四套独立网站或分离的前后端。该项目主要是校内表单和业务状态，分开部署会增加登录态、路由和数据库对接成本。依据为 FR-04、FR-05、FR-09、FR-12。

### ADR-002 复用会话、默认 User 和显式表单字段

采用 Django 默认 User、`UserCreationForm`、`LoginView`、`LogoutView` 与 Session/CSRF。资料表单只暴露昵称，权限从当前账号判断。备选中自写密码处理、分模块维护用户表、给资料表单开放全字段会增加安全和迁移风险。依据为 FR-01～FR-03、NFR-02。

### ADR-003 公共状态机、事务与数据库唯一约束

按 [共享锁](../../core/locking.py) 固定锁定 Listing 再处理 ACTIVE 预订。用事务同时更新两个模型，数据库对每件物品 ACTIVE 预订和买家请求标识做唯一约束。备选是只在前端禁用按钮，或先普通查询再写入。并发时两个请求可能基于同一个旧状态写入，无法靠界面保证唯一。依据为 FR-06～FR-09、FR-11、NFR-01。

### ADR-004 锁内确认到期并让重试只影响目标记录

在获取锁后读取当前时间，释放已到期占用，再按权限和状态处理目标预订。重放已终止记录不复活，业务冲突采用状态码返回，让已执行的到期归一化可以提交。备选为锁外取时钟、依赖后台每轮即时执行、抛异常回滚正常冲突。等待锁跨过到期边界或后台停运时，这些方案会出现访问失准或到期回收失效。依据为 FR-07～FR-10。

### ADR-005 个人 SQLite 与 PostgreSQL 并发验收

本地默认 SQLite，GitHub Actions 用 PostgreSQL 执行真实行锁和竞争测试。备选为每位成员从第一天安装 PostgreSQL，或全程 SQLite。前者提高开工成本，后者无法验证 PostgreSQL 竞争行为。依据为 FR-12、NFR-01、NFR-03。

### ADR-006 隐藏与审计一并提交

管理动作使用 `is_staff` 校验。隐藏物品、终止有效预订和记录处理原因在一个事务内执行。备选为硬删除物品或仅从列表屏蔽。需要保留预订历史，且后台动作后不能留下仍可确认的有效记录。依据为 FR-11、NFR-01、NFR-02。
