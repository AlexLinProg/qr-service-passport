from app.db import get_db


def test_passport_page(client):
    html = client.get("/p/abc").get_data(as_text=True)
    assert "Test AC-1" in html
    assert "31.01.2026" in html
    assert "31.01.2027" in html  # следующее обслуживание через 12 месяцев
    assert "Кондиционер" in html


def test_passport_hides_client_data(client):
    html = client.get("/p/abc").get_data(as_text=True)
    assert "Тестовая" not in html


def test_unknown_token(client):
    assert client.get("/p/nope").status_code == 404


def requests_count(app):
    with app.app_context():
        return get_db().execute("SELECT COUNT(*) FROM requests").fetchone()[0]


def test_request_saved(app, client, post):
    r = post("/p/abc/request", {"contact": "@client", "message": "капает"}, follow_redirects=True)
    assert "Заявка отправлена" in r.get_data(as_text=True)
    assert requests_count(app) == 1


def test_request_needs_contact(app, post):
    post("/p/abc/request", {"contact": " "})
    assert requests_count(app) == 0


def test_request_honeypot(app, post):
    post("/p/abc/request", {"contact": "bot", "website": "http://spam"})
    assert requests_count(app) == 0


def test_request_limit(app, post):
    for _ in range(5):
        post("/p/abc/request", {"contact": "@client"})
    assert requests_count(app) == 3


def test_request_without_csrf(app, client):
    assert client.post("/p/abc/request", data={"contact": "@client"}).status_code == 400
    assert requests_count(app) == 0
