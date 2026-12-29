from datetime import date

from app.dates import add_months, days_left_text, next_service, status


def test_add_months_end_of_month():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)


def test_next_service_from_install_or_last_service():
    assert next_service("2026-03-10", 6) == date(2026, 9, 10)
    assert next_service("2026-03-10", 6, "2026-08-01") == date(2027, 2, 1)


def test_status():
    today = date(2026, 6, 1)
    assert status(date(2026, 5, 31), today) == "overdue"
    assert status(date(2026, 6, 1), today) == "soon"
    assert status(date(2026, 7, 1), today, soon_days=30) == "soon"
    assert status(date(2026, 7, 2), today, soon_days=30) == "ok"


def test_days_left_text():
    today = date(2026, 6, 1)
    assert days_left_text(date(2026, 6, 1), today) == "сегодня"
    assert days_left_text(date(2026, 6, 4), today) == "через 3 дн."
    assert days_left_text(date(2026, 5, 30), today) == "просрочено на 2 дн."
