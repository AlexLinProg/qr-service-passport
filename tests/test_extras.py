from app.db import get_db
from app.demo import fill_demo


def test_qr_svg(master_client):
    r = master_client.get("/master/1/qr.svg")
    assert r.status_code == 200 and r.mimetype == "image/svg+xml"
    assert b"<svg" in r.data


def test_qr_uses_public_url(master_client):
    html = master_client.get("/master/1").get_data(as_text=True)
    assert "https://example.org/p/abc" in html


def test_stickers(master_client):
    html = master_client.get("/master/stickers").get_data(as_text=True)
    assert html.count('class="sticker"') == 1
    assert "0001" in html


def test_stickers_range(master_client, post):
    post("/master/new", {"kind": "ac", "model": "Second", "installed_on": "2026-02-01"})
    html = master_client.get("/master/stickers?from=2&to=2").get_data(as_text=True)
    assert html.count('class="sticker"') == 1 and "0002" in html


def test_requests_list_and_close(app, master_client, post):
    post("/p/abc/request", {"contact": "@client", "message": "шумит"})
    html = master_client.get("/master/requests").get_data(as_text=True)
    assert "@client" in html and "шумит" in html
    post("/master/requests/1/close")
    with app.app_context():
        assert get_db().execute("SELECT closed FROM requests WHERE id = 1").fetchone()[0] == 1


def test_csv(app, master_client):
    with app.app_context():
        fill_demo()
    r = master_client.get("/master/export.csv")
    text = r.data.decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0].startswith("Номер;Срок;Статус")
    assert len(lines) > 1
    assert all("скоро" in line or "просрочено" in line for line in lines[1:])


def test_demo_has_all_statuses(app, master_client):
    with app.app_context():
        assert fill_demo() == 10
    html = master_client.get("/master/?show=all").get_data(as_text=True)
    for s in ("status-overdue", "status-soon", "status-ok"):
        assert s in html
