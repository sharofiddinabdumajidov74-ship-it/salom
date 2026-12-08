import os
import json
import html
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, Response
import psycopg

app = Flask(__name__, static_folder=".", static_url_path="")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(DATABASE_URL, connect_timeout=10)

def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS answers (
                id BIGSERIAL PRIMARY KEY,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                answers JSONB NOT NULL
            )
        """)

@app.get("/")
def home():
    return send_from_directory(".", "index.html")

@app.get("/health")
def health():
    return jsonify({"status": "ok"})

@app.post("/submit")
def submit():
    data = request.get_json(silent=True) or {}
    answers = data.get("answers")
    if not isinstance(answers, dict) or set(answers.keys()) != {"1", "2", "3", "4"}:
        return jsonify({"error": "invalid answers"}), 400
    if not all(isinstance(answers[k], str) and len(answers[k]) <= 300 for k in ("1","2","3","4")):
        return jsonify({"error": "invalid answer values"}), 400
    try:
        init_db()
        with db() as conn:
            conn.execute("INSERT INTO answers (answers) VALUES (%s)", (json.dumps(answers, ensure_ascii=False),))
    except Exception:
        app.logger.exception("Could not save submitted answers")
        return jsonify({"error": "Could not save answers"}), 503
    return jsonify({"saved": True})

def require_admin(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth = request.authorization
        if not ADMIN_PASSWORD or not auth or auth.username != "owner" or auth.password != ADMIN_PASSWORD:
            return Response("Admin login required", 401, {"WWW-Authenticate": 'Basic realm="Private answers"'})
        return fn(*args, **kwargs)
    return wrapper

@app.get("/admin")
@require_admin
def admin():
    init_db()
    with db() as conn:
        rows = conn.execute("SELECT id, created_at, answers FROM answers ORDER BY id DESC LIMIT 100").fetchall()
    labels = {"1":"Қаҳва ва сайр","2":"Учрашув вақти","3":"Учрашувдаги хоҳиши","4":"Учрашув ҳақидаги фикри"}
    parts = [
        "<!doctype html><html lang='uz'><meta charset='utf-8'><meta name='viewport' content='width=device-width'>",
        "<title>Осиё — жавоблар</title><body style='font-family:system-ui;max-width:760px;margin:35px auto;padding:0 16px;background:#fff8f5;color:#432b36'>",
        "<h1>Осиёнинг жавоблари</h1><p>Охирги 100 та жавоб.</p>"
    ]
    if not rows:
        parts.append("<p>Ҳозирча жавоблар йўқ.</p>")
    for rid, created, answers in rows:
        parts.append(f"<section style='background:white;border-radius:16px;padding:18px;margin:14px 0'><small>#{rid} · {created.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}</small>")
        for k in ("1","2","3","4"):
            parts.append(f"<p><b>{html.escape(labels[k])}:</b> {html.escape(str(answers.get(k,'—')))}</p>")
        parts.append("</section>")
    parts.append("</body></html>")
    return "".join(parts)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
