import pytest

from app import create_app
from app.db import get_db, init_db
from app import master


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.db"),
        "SECRET_KEY": "test",
        "MASTER_PASSWORD": "secret-pw",
        "PUBLIC_URL": "https://example.org",
    })
    with app.app_context():
        init_db()
        get_db().execute(
            "INSERT INTO installations (token, kind, model, installed_on, interval_months, client_name, address)"
            " VALUES ('abc', 'ac', 'Test AC-1', '2026-01-31', 12, 'Тест', 'ул. Тестовая, 1')"
        )
        get_db().commit()
    master.FAILED.clear()
    yield app
    master.FAILED.clear()


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client):
    client.get("/")
    with client.session_transaction() as s:
        if "csrf" not in s:
            s["csrf"] = "t" * 32
        return s["csrf"]


class Poster:
    def __init__(self, client):
        self.client = client

    def __call__(self, url, data=None, **kw):
        data = dict(data or {})
        data.setdefault("csrf_token", csrf(self.client))
        return self.client.post(url, data=data, **kw)


@pytest.fixture
def post(client):
    return Poster(client)


@pytest.fixture
def master_client(client, post):
    post("/master/login", {"password": "secret-pw"})
    return client
