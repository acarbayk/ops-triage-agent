"""Stand-in for an external payment provider; the upstream_dependency_down fault stops it."""
from flask import Flask, jsonify

app = Flask(__name__)


@app.post("/v1/charges")
def charge():
    return jsonify(status="ok")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9000)
