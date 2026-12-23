"""Small shop API: products (cached in Redis), checkout (PostgreSQL + payment gateway)."""
import os

import psycopg
import redis
import requests
from flask import Flask, jsonify, request
from prometheus_client import generate_latest

app = Flask(__name__)
cache = redis.Redis.from_url(os.environ["REDIS_URL"], socket_timeout=1)


def db():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3)


@app.get("/api/products")
def products():
    cached = cache.get("products")
    if cached:
        return cached, 200, {"Content-Type": "application/json"}
    with db() as conn:
        rows = conn.execute("SELECT id, name, price FROM products ORDER BY id LIMIT 50").fetchall()
    body = jsonify([{"id": r[0], "name": r[1], "price": float(r[2])} for r in rows])
    cache.setex("products", 30, body.get_data())
    return body


@app.post("/api/checkout")
def checkout():
    sku = (request.get_json(silent=True) or {}).get("sku", "SKU-1")
    with db() as conn:
        conn.execute("UPDATE inventory SET stock = stock - 1 WHERE sku = %s", (sku,))
    r = requests.post(os.environ["PAYGATE_URL"] + "/v1/charges", json={"sku": sku}, timeout=3)
    r.raise_for_status()
    return jsonify(status="paid")


@app.get("/metrics")
def metrics():
    return generate_latest()
