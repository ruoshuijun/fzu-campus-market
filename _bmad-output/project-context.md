# 项目约定

本文件将早期 [公共约定](../docs/公共约定.md) 和最终接口整理为实施规则。开发期来源见 [公共基础提交](https://github.com/ruoshuijun/fzu-campus-market/commit/83dbbb0978bb880c221020193f4e4dd451d0a7ba)。

1. 使用 Python 3.13、Django 5.2、同一个项目和数据库模型。SQLite 用于个人开发，PostgreSQL 用于行锁及并发验收。
2. 模块分别为账号、物品、预订和管理台。公共模型和迁移由成员四协调，修改共享接口先同步。
3. 复用 Django User、Session、CSRF 和服务端权限检查。请求携带的卖家、买家或管理员字段不作为身份。
4. 状态写入在事务中先锁 Listing，再读写对应 Reservation。编辑、下架、预订、确认、取消和隐藏共用这个顺序。
5. 检查授权后才执行到期归一化。锁内取当前时刻，`now >= expires_at` 是到期，相应失败状态码要允许合法的到期释放提交。
6. 每件物品最多一条 ACTIVE，同一买家和 `request_key` 的重试不创建第二条记录。已终止记录不能被重试复活。
7. 物品价格用 Decimal，公开列表条件在数据库筛选，并以既有排序分页，翻页保留有效筛选条件。
8. 预订时长读取 `RESERVATION_TTL_SECONDS`。数据库存 UTC，页面按上海时区展示。
9. 保留模板中的 `bookings/_reserve_button.html` 和 `bookings/_seller_actions.html` 接入点。表单 POST 带 CSRF，预订接口的状态响应走统一结果结构。
10. PR 验收包含配置检查、迁移检查和真实运行过的测试。SQLite 跳过的并发测试必须单独说明。关键 AI 判断记录原建议、依据和结果。
