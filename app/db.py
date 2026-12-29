import sqlite3
from pathlib import Path

import click
from flask import current_app, g

# установка + дата последнего обслуживания одним запросом
ITEMS_SQL = (
    "SELECT i.*, (SELECT MAX(s.done_on) FROM services s WHERE s.installation_id = i.id)"
    " AS last_service_on FROM installations i"
)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    get_db().executescript(schema)


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("база готова")


def init_app(app):
    from .demo import demo_command

    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(demo_command)
