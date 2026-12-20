import os
from flask import Flask, request, redirect
from backend.handlers import api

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


if __name__ == "__main__":
    app.run(port=5000)
