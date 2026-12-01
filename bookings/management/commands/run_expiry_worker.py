import time

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, connection
from django.utils import timezone

from bookings.services import expire_due


class Command(BaseCommand):
    help = "每 60 秒回收一次到期预订，Ctrl+C 退出；--once 只执行一轮便于手动检查"

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=int, default=60, help="轮询间隔秒数，默认 60")
        parser.add_argument("--once", action="store_true", help="只执行一轮后退出")

    def handle(self, *args, **options):
        interval = options["interval"]
        if interval < 1:
            raise CommandError("--interval 必须大于 0")
        once = options["once"]
        self.stdout.write(f"到期回收 worker 已启动：每 {interval} 秒执行一次，按 Ctrl+C 退出。")
        try:
            while True:
                # 事务块内关闭连接会破坏外层事务（TestCase 的原子块），此时交给框架管理。
                if not connection.in_atomic_block:
                    close_old_connections()
                stamp = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M:%S")
                try:
                    count = expire_due()
                except Exception as exc:  # 单轮数据库异常不应杀死长期运行的 worker
                    if once:
                        raise
                    self.stderr.write(f"[{stamp}] 本轮回收失败：{exc}")
                else:
                    self.stdout.write(f"[{stamp}] 已释放 {count} 条到期预订")
                if once:
                    break
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("已停止到期回收 worker。"))
