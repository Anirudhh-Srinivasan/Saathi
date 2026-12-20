import os
from datetime import timedelta

from flask import Flask, redirect, request

from backend.core import now
from backend.handlers import api, service

os.environ.setdefault("MOCK_AWS", "1")
app = Flask(__name__, static_folder="frontend", static_url_path="")


@app.get("/")
def index():
    return redirect("/family.html")


@app.after_request
def cors(response):
    response.headers.update(
        {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        }
    )
    return response


@app.route("/patients", defaults={"path": ""}, methods=["POST"])
@app.route("/patients/<path:path>", methods=["GET", "POST"])
@app.route("/events/<path:path>", methods=["POST"])
def route(path):
    r = api(
        {
            "rawPath": request.path,
            "requestContext": {"http": {"method": request.method}},
            "body": request.get_data(as_text=True),
        }
    )
    return r["body"], r["statusCode"], r["headers"]


def schedule_rule(job):
    t = now()
    due = t.replace(hour=0, minute=5, second=0, microsecond=0)
    if job == "weekly":
        due = due.replace(hour=20, minute=0) + timedelta(days=6 - t.weekday())
    if due <= t:
        due += timedelta(days=7 if job == "weekly" else 1)

    def invoke(payload):
        schedule_rule(job)
        api(payload)

    service().db.schedule(due, {"job": job}, invoke)


if __name__ == "__main__":
    if os.environ["MOCK_AWS"] == "1":
        schedule_rule("weather")
        schedule_rule("weekly")
    app.run(port=5000)
