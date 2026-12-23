import segno
from flask import current_app, url_for


def passport_url(token):
    base = current_app.config.get("PUBLIC_URL")
    if base:
        return base.rstrip("/") + url_for("passport.show", token=token)
    return url_for("passport.show", token=token, _external=True)


def qr_svg(data, color="#000000"):
    # без размеров, только viewBox - размер задаём в CSS
    return segno.make(data, error="m").svg_inline(dark=color, border=2, omitsize=True)
