import os

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

load_dotenv()

app = Flask(__name__)

ALLOWED_ORIGINS = [
    "https://solomonnjapit.github.io",
    r"http://localhost:\d+",
    r"http://127\.0\.0\.1:\d+",
]
CORS(app, origins=ALLOWED_ORIGINS)

CLIENT_ID = os.getenv("PAYPAL_CLIENT_ID")
CLIENT_SECRET = os.getenv("PAYPAL_CLIENT_SECRET")
MODE = os.getenv("PAYPAL_MODE", "sandbox")

if not CLIENT_ID or not CLIENT_SECRET:
    raise SystemExit("Missing PayPal credentials")

BASE_URL = (
    "https://api-m.paypal.com"
    if MODE == "live"
    else "https://api-m.sandbox.paypal.com"
)

# Deposit amounts in USD. The keys match the option values in the booking form.
# Prices live on the server so customers cannot change them in the browser.
DEPOSITS = {
    "end-to-end": {"name": "End-to-End Trip Planning - Deposit", "amount": "100.00"},
    "luxury": {"name": "Bespoke Luxury Travel - Deposit", "amount": "250.00"},
    "eco": {"name": "Adventure & Eco-Tourism - Deposit", "amount": "100.00"},
}


def get_access_token():
    response = requests.post(
        f"{BASE_URL}/v1/oauth2/token",
        auth=(CLIENT_ID, CLIENT_SECRET),
        data={"grant_type": "client_credentials"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["access_token"]


def paypal_headers():
    return {
        "Authorization": f"Bearer {get_access_token()}",
        "Content-Type": "application/json",
    }


@app.route("/")
def health():
    return jsonify({"status": "ok", "mode": MODE})


@app.route("/api/config")
def config():
    return jsonify({"client_id": CLIENT_ID})


@app.route("/api/create-order", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    deposit = DEPOSITS.get(data.get("package"))
    if not deposit:
        return jsonify({"error": "Unknown trip type"}), 400

    payload = {
        "intent": "CAPTURE",
        "purchase_units": [
            {
                "description": deposit["name"],
                "amount": {"currency_code": "USD", "value": deposit["amount"]},
            }
        ],
    }
    response = requests.post(
        f"{BASE_URL}/v2/checkout/orders",
        json=payload,
        headers=paypal_headers(),
        timeout=30,
    )
    return jsonify(response.json()), response.status_code


@app.route("/api/capture-order/<order_id>", methods=["POST"])
def capture_order(order_id):
    if not order_id.isalnum():
        return jsonify({"error": "Invalid order ID"}), 400

    response = requests.post(
        f"{BASE_URL}/v2/checkout/orders/{order_id}/capture",
        headers=paypal_headers(),
        timeout=30,
    )
    return jsonify(response.json()), response.status_code


if __name__ == "__main__":
    app.run(port=5000)