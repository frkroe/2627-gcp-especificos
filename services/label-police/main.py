"""label-police: checks that every new BigQuery dataset carries the mandatory labels.

Eventarc calls this service when the audit log records a BigQuery `InsertDataset` (somebody
created a dataset). The service reads the dataset's labels and logs an OK or a WARNING with the
name of whoever created it.

Day-2 recorded demo and extras E7 (E9 with Owner rights). The audit-log trigger needs roles/eventarc.eventReceiver for the
trigger's service account: a grant only an Owner can make.
"""
import json
import os
import re

from flask import Flask, request
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

app = Flask(__name__)

REQUIRED_LABELS = set(re.split(r"[,;]", os.getenv("REQUIRED_LABELS", "env,owner,course")))


def log(severity, message, **fields):
    """Structured log line: Cloud Logging reads `severity` and `message` from the JSON."""
    print(json.dumps({"severity": severity, "message": message, **fields}), flush=True)


@app.post("/")
def handle_event():
    entry = request.get_json(silent=True) or {}
    payload = entry.get("protoPayload", {})
    resource = payload.get("resourceName", "")          # projects/P/datasets/D
    parts = resource.split("/")
    if len(parts) != 4 or parts[2] != "datasets":
        log("INFO", f"Not a dataset: {resource}")
        return ("ignored", 200)
    project, dataset = parts[1], parts[3]
    who = payload.get("authenticationInfo", {}).get("principalEmail", "unknown")

    try:
        labels = bigquery.Client(project=project).get_dataset(f"{project}.{dataset}").labels or {}
    except NotFound:
        log("INFO", f"Dataset {dataset} is already gone")
        return ("gone", 200)                            # permanent: nothing left to check
    missing = sorted(REQUIRED_LABELS - set(labels))
    if missing:
        log("WARNING", f"Dataset {dataset} created by {who} is missing labels: {', '.join(missing)}",
            dataset=dataset, created_by=who, missing_labels=missing)
    else:
        log("INFO", f"Dataset {dataset} created by {who} has all required labels", dataset=dataset)
    return ("checked", 200)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
