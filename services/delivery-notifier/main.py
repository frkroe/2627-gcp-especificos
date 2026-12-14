"""delivery-notifier: a second receiver for the same deliveries (extras E6, fan-out).

A second Eventarc trigger on the topic `station-inventory` sends every announcement here too.
In real life this would post to the operations team's chat; here it writes one log line.
"""
import base64
import json
import os

from flask import Flask, request

app = Flask(__name__)


@app.post("/")
def handle_event():
    body = request.get_json(silent=True) or {}
    try:
        data = json.loads(base64.b64decode(body.get("message", {}).get("data", "")).decode("utf-8"))
    except (ValueError, TypeError):
        data = {}
    print(json.dumps({"severity": "NOTICE",
                      "message": f"New delivery from the contractor: {data.get('name', '?')} "
                                 f"(event {request.headers.get('ce-id', '?')})"}), flush=True)
    return ("notified", 200)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
