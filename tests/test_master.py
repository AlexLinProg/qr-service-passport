from app.db import get_db

GOOD = {"kind": "filter", "model": "Filter F-2", "installed_on": "2026-05-01", "interval_months": "6",
        "client_name": "Пётр", "address": "ул. Новая, 2"}


def test_master_needs_login(client):
    r = client.get("/master/")
    assert r.status_code == 302 and "/master/login" in r.headers["Location"]


def test_wrong_password(client, post):
    r = post("/master/login", {"password": "nope"})
    assert "Неверный пароль" in r.get_data(as_text=True)
    assert client.get("/master/").status_code == 302


def test_login_redirect_only_to_own_pages(post):
    r = post("/master/login?next=//evil.example", {"password": "secret-pw"})
    assert r.headers["Location"] == "/master/"


def test_login_lock_after_failures(client, post):
    codes = [post("/master/login", {"password": "nope"}).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429
    # даже верный пароль не пускает, пока блокировка
    assert post("/master/login", {"password": "secret-pw"}).status_code == 429


def test_list(master_client):
    html = master_client.get("/master/?show=all").get_data(as_text=True)
    assert "Test AC-1" in html


def test_add_installation(app, master_client, post):
    r = post("/master/new", GOOD)
    assert r.status_code == 302
    with app.app_context():
        row = get_db().execute("SELECT * FROM installations WHERE model = 'Filter F-2'").fetchone()
    assert row["interval_months"] == 6 and len(row["token"]) >= 12


def test_add_validation(app, master_client, post):
    bad = dict(GOOD, model="", installed_on="2999-01-01")
    html = post("/master/new", bad).get_data(as_text=True)
    assert "модель" in html.lower()
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM installations").fetchone()[0] == 1


def test_bad_manual_url(master_client, post):
    html = post("/master/new", dict(GOOD, manual_url="javascript:alert(1)")).get_data(as_text=True)
    assert "http" in html


def test_service_moves_due_date(master_client, post):
    post("/master/1/service", {"done_on": "2026-06-15", "work": "чистка"})
    html = master_client.get("/master/1").get_data(as_text=True)
    assert "15.06.2027" in html and "чистка" in html


def test_search(master_client):
    assert "Test AC-1" in master_client.get("/master/?show=all&q=тестовая").get_data(as_text=True)
    assert "Test AC-1" not in master_client.get("/master/?show=all&q=нетакого").get_data(as_text=True)


def test_delete(master_client, post, client):
    post("/master/1/delete")
    assert client.get("/p/abc").status_code == 404
