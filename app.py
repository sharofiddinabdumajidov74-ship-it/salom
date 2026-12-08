import os
import json
import urllib.request
import urllib.error
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__, static_folder=".", static_url_path="")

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

    token = os.environ.get("BOT_TOKEN")
    chat_id = os.environ.get("OWNER_CHAT_ID")
    if not token or not chat_id:
        return jsonify({"error": "Telegram bot is not configured yet"}), 503

    labels = {
        "1": "Қаҳва ва сайр",
        "2": "Учрашув вақти",
        "3": "Учрашувдаги хоҳиши",
        "4": "Учрашув ҳақидаги фикри",
    }
    lines = ["💌 Осиёнинг жавоблари:"]
    for key in ("1", "2", "3", "4"):
        value = str(answers.get(key, "—"))[:300]
        lines.append(f"{labels[key]}: {value}")
    lines.append("")
    lines.append("Осиё жавобларини Telegram орқали юборишга розилик берди.")

    payload = json.dumps({
        "chat_id": chat_id,
        "text": "\n".join(lines)
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not result.get("ok"):
            return jsonify({"error": "Telegram rejected the message"}), 502
    except (urllib.error.URLError, TimeoutError, ValueError):
        return jsonify({"error": "Telegram delivery failed"}), 502

    return jsonify({"sent": True})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
