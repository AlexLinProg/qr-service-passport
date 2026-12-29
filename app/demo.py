# Демо-база: вымышленные установки, чтобы показать, как всё выглядит.
# Даты считаются от сегодняшнего дня, так что в списке всегда есть и просроченные, и "скоро".
from datetime import date, timedelta

import click

from .db import get_db, init_db

PHONE = "+7 (XXX) XXX-XX-XX"

# token, тип, модель, сколько дней назад поставили, интервал, клиент, адрес, обслуживания (дней назад, что делали)
DEMO = [
    ("demo1", "ac", "Ballu BSD-09HN1", 380, 12, "Ирина", "ул. Садовая, 12, кв. 5", []),
    ("demo2", "ac", "Haier HSU-12HPL", 700, 12, "Олег", "пр. Мира, 40, кв. 18", [(350, "чистка, дозаправка")]),
    ("demo3", "filter", "Аквафор Трио", 170, 6, "Наталья", "ул. Лесная, 3", []),
    ("demo4", "osmos", "Гейзер Престиж", 200, 6, "Кафе на Центральной", "ул. Центральная, 7", []),
    ("demo5", "ac", "Electrolux EACS-07", 300, 12, "Дмитрий", "ул. Заречная, 21, кв. 44", []),
    ("demo6", "filter", "Барьер Профи", 90, 6, "Светлана", "ул. Школьная, 9", []),
    ("demo7", "ac", "Royal Clima RC-V29", 1100, 12, "Офис, 2 этаж", "ул. Промышленная, 1", [(730, "чистка"), (360, "чистка, замена дренажа")]),
    ("demo8", "osmos", "Аквафор Морион", 30, 6, "Анна", "пер. Тихий, 4", []),
    ("demo9", "ac", "Hisense AS-09UW4", 15, 12, "Сергей", "ул. Новая, 15, кв. 2", []),
    ("demo10", "filter", "Гейзер Био", 400, 6, "Виктор", "СНТ Ромашка, уч. 31", [(220, "замена картриджей")]),
]


def fill_demo(today=None):
    today = today or date.today()
    db = get_db()
    db.execute("DELETE FROM installations")
    db.execute("DELETE FROM sqlite_sequence WHERE name IN ('installations', 'services', 'requests')")
    for token, kind, model, ago, interval, client, address, services in DEMO:
        cur = db.execute(
            "INSERT INTO installations (token, kind, model, installed_on, interval_months, client_name,"
            " client_phone, address) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (token, kind, model, (today - timedelta(days=ago)).isoformat(), interval, client, PHONE, address),
        )
        for done_ago, work in services:
            db.execute("INSERT INTO services (installation_id, done_on, work) VALUES (?, ?, ?)",
                       (cur.lastrowid, (today - timedelta(days=done_ago)).isoformat(), work))
    db.execute("INSERT INTO requests (installation_id, name, contact, message) VALUES (1, ?, ?, ?)",
               ("Ирина", PHONE, "Капает с внутреннего блока, можно на этой неделе?"))
    db.commit()
    return len(DEMO)


@click.command("demo")
def demo_command():
    """Заполнить базу демо-установками (старые данные удаляются)."""
    init_db()
    n = fill_demo()
    click.echo(f"добавил {n} демо-установок, паспорт: /p/demo1")
