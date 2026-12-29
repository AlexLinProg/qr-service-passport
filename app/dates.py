import calendar
from datetime import date


def add_months(d, months):
    # 31 января + 1 месяц = 28/29 февраля, а не 3 марта
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def parse(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def next_service(installed_on, interval_months, last_service_on=None):
    start = parse(last_service_on) or parse(installed_on)
    return add_months(start, interval_months)


def days_left_text(due, today=None):
    left = (due - (today or date.today())).days
    if left < 0:
        return f"просрочено на {-left} дн."
    if left == 0:
        return "сегодня"
    return f"через {left} дн."


def status(due, today=None, soon_days=30):
    today = today or date.today()
    left = (due - today).days
    if left < 0:
        return "overdue"
    if left <= soon_days:
        return "soon"
    return "ok"
