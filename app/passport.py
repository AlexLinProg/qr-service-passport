from flask import Blueprint, abort, render_template

from .db import get_db

bp = Blueprint("passport", __name__)


@bp.get("/p/<token>")
def show(token):
    item = get_db().execute(
        "SELECT * FROM installations WHERE token = ?", (token,)
    ).fetchone()
    if item is None:
        abort(404)
    return render_template("passport.html", item=item)
