"""inventory-guard: checks every inventory the contractor delivers, and loads only the good ones.

Eventarc calls this service (HTTP POST, CloudEvents format) when a file is delivered. It understands
two kinds of events, so the same code works with two triggers:

  - google.cloud.pubsub.topic.v1.messagePublished  (Lab 5: the contractor announces the file on the
    Pub/Sub topic `station-inventory`; the message data is {"bucket": ..., "name": ...})
  - google.cloud.storage.object.v1.finalized       (the bucket itself sends the event; needs a
    permission our Editor role can't grant, see Lab 5.3 and the recorded demo)

What it does with a file deliveries/*.csv:
  - the file breaks a rule  -> moves it to rejected/, logs which rules failed, answers 200
  - the file is fine         -> loads it into BigQuery with WRITE_TRUNCATE, answers 200
  - BigQuery or Cloud Storage fails (a temporary problem) -> answers 500, so Eventarc tries again
The rules are the same as in the Lab 4 quality scan (catalog/dq_inventory.yaml).
"""
import base64
import csv
import io
import json
import os

from flask import Flask, request
from google.cloud import bigquery, storage

app = Flask(__name__)

TABLE = os.getenv("INVENTORY_TABLE", "inventory.stations")    # dataset.table in the service's project
COLUMNS = ["station_id", "name", "latitude", "longitude", "capacity", "status", "inspected_on"]
SCHEMA = [
    bigquery.SchemaField("station_id", "INTEGER"),
    bigquery.SchemaField("name", "STRING"),
    bigquery.SchemaField("latitude", "FLOAT"),
    bigquery.SchemaField("longitude", "FLOAT"),
    bigquery.SchemaField("capacity", "INTEGER"),
    bigquery.SchemaField("status", "STRING"),
    bigquery.SchemaField("inspected_on", "DATE"),
]
STATUSES = {"active", "works", "closed"}


def log(severity, message, **fields):
    """One structured log line: Cloud Logging reads `severity` and `message` from the JSON."""
    print(json.dumps({"severity": severity, "message": message, **fields}), flush=True)


def file_from_event(body):
    """Return (bucket, name) of the delivered file, whatever the event type."""
    if "message" in body:                                   # Pub/Sub: the file is in the message data
        data = base64.b64decode(body["message"].get("data", "")).decode("utf-8")
        body = json.loads(data)
    return body.get("bucket"), body.get("name", "")         # Cloud Storage: the body IS the object


def check(rows):
    """Apply the quality rules. Returns {rule: [station_ids that break it]} (empty = all good)."""
    failed = {}

    def bad(rule, sid):
        failed.setdefault(rule, []).append(sid)

    seen = set()
    for r in rows:
        sid = r.get("station_id", "")
        try:
            capacity = int(r["capacity"])
            lat, lon = float(r["latitude"]), float(r["longitude"])
        except (KeyError, TypeError, ValueError):
            bad("numbers are numbers", sid)
            continue
        if sid in seen:
            bad("station_id is unique", sid)
        seen.add(sid)
        if not (r.get("name") or "").strip():
            bad("name is not empty", sid)
        if not 0 <= capacity <= 60:
            bad("capacity between 0 and 60", sid)
        if r.get("status") not in STATUSES:
            bad("status is active, works or closed", sid)
        if r.get("status") == "active" and capacity <= 0:
            bad("an active station has docks", sid)
        if not (39.40 <= lat <= 39.55 and -0.45 <= lon <= -0.30):
            bad("inside Valencia", sid)
    return failed


@app.post("/")
def handle_event():
    # CloudEvent attributes arrive as ce-* HTTP headers, the event data as the JSON body
    event_id = request.headers.get("ce-id", "?")
    event_type = request.headers.get("ce-type", "?")
    try:
        bucket, name = file_from_event(request.get_json(silent=True) or {})
    except (ValueError, TypeError) as err:
        log("ERROR", f"Event {event_id}: unreadable event data ({err}): ignored", event_id=event_id)
        return ("bad event", 200)          # retrying won't fix a broken message: acknowledge it
    log("INFO", f"Event {event_id} ({event_type}): gs://{bucket}/{name}", event_id=event_id, file=name)

    if not (name.startswith("deliveries/") and name.endswith(".csv")):
        log("INFO", f"{name}: not a delivery, ignored", event_id=event_id)
        return ("ignored", 200)            # 2xx = handled: Eventarc won't send it again

    blob = storage.Client().bucket(bucket).blob(name)
    if not blob.exists():
        log("WARNING", f"{name} does not exist (already handled?): nothing to do", event_id=event_id)
        return ("file not found", 200)     # permanent: retrying won't make the file appear

    rows = list(csv.DictReader(io.StringIO(blob.download_as_text(encoding="utf-8"))))
    if not rows or list(rows[0].keys()) != COLUMNS:
        failed = {"the expected columns": [",".join(rows[0].keys()) if rows else "empty file"]}
    else:
        failed = check(rows)

    if failed:
        target = "rejected/" + name.split("/", 1)[1]
        storage.Client().bucket(bucket).copy_blob(blob, blob.bucket, target)
        blob.delete()
        summary = "; ".join(f"{rule}: {len(ids)} rows (e.g. {', '.join(map(str, ids[:3]))})"
                            for rule, ids in failed.items())
        log("WARNING", f"REJECTED {name} -> {target}. Failed rules: {summary}",
            event_id=event_id, file=name, failed_rules={k: v[:10] for k, v in failed.items()})
        return ("rejected", 200)           # a bad file is a permanent error: 200, never 500

    client = bigquery.Client()
    job = client.load_table_from_uri(
        f"gs://{bucket}/{name}", f"{client.project}.{TABLE}",
        job_config=bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.CSV, skip_leading_rows=1, schema=SCHEMA,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE))   # the latest inventory wins
    job.result()   # raises on error -> HTTP 500 -> Eventarc tries again (a temporary problem may go away)
    log("INFO", f"LOADED {name}: {job.output_rows} rows into {TABLE}", event_id=event_id, file=name,
        rows=job.output_rows)
    return (f"loaded {job.output_rows} rows", 200)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
