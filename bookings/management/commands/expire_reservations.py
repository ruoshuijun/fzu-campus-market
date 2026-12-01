from django.core.management.base import BaseCommand, CommandError

from bookings.services import expire_due


class Command(BaseCommand):
    help = "单次回收全部到期预订（可重复执行，返回实际释放数量）"

    def handle(self, *args, **options):
        try:
            count = expire_due()
        except NotImplementedError as exc:  # 保留旧占位的显式失败语义
            raise CommandError(str(exc)) from exc
        if count:
            self.stdout.write(self.style.SUCCESS(f"已释放 {count} 条到期预订"))
        else:
            self.stdout.write("没有到期的预订需要释放")
