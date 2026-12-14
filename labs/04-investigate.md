# Lab 4 – Investigate the wrong numbers

⏱ 40 min

> 🔎 **Brief.** Monday 08:00. The operations dashboard (`analytics.station_occupancy`) shows stations at 140 % and stations with no occupancy at all, and the vans are driving to the wrong places. Nobody changed any code over the holidays. Your job: find out **which data** is wrong, **where it came from**, and **which rules** it breaks, with Google Cloud's data catalog: **Knowledge Catalog**.

✅ **Done when:** you can name the file, the job and the broken rules behind 140 %, and the riders table is marked as personal data.

> **Naming:** *Knowledge Catalog* was called *Dataplex Universal Catalog* until April 2026. The API, the `gcloud dataplex` commands and the IAM roles keep the name *Dataplex*: you'll see both names.

The marks (▶ guided, ✏️ fill in, 🧭 free, 🔮 predict, 🤔 discuss) work as in Lab 1.

```bash
cd 2627-gcp-especificos
git pull
source config.env
```

Did `./scripts/catch-up-day2.sh` finish (`Done. You can start Lab 4.`)? If not, run it now: everything below needs its tables.

First, the symptom. In **BigQuery Studio**:

```sql
SELECT station_id, name, bikes_available, capacity, occupancy_pct
FROM analytics.station_occupancy
WHERE occupancy_pct > 100 OR occupancy_pct IS NULL
ORDER BY occupancy_pct DESC;
```

Some stations even appear **twice**. Keep this tab open.

## 4.1 ▶ Start the quality scan first (it runs while you search)

The contractor's inventory is in `inventory.stations`. Read the six rules in `catalog/dq_inventory.yaml`: unique stations, a name, capacity 0–60, a known status, active stations have docks, coordinates inside Valencia. Then create a **data quality scan** with them, and start it. `--on-demand=true` means "runs when somebody starts it" (instead of on a schedule): creating it doesn't run it.

```bash
gcloud dataplex datascans create data-quality inventory-quality \
  --location="$REGION" \
  --data-source-resource="//bigquery.googleapis.com/projects/$PROJECT_ID/datasets/inventory/tables/stations" \
  --data-quality-spec-file=catalog/dq_inventory.yaml \
  --on-demand=true

gcloud dataplex datascans run inventory-quality --location="$REGION"
```

It takes 3–5 minutes. We read the results in 4.5.

## 4.2 🧭 Search: what do we have?

BigQuery tables are in the catalog **automatically**: nobody registered them. Use **Knowledge Catalog → Search** in the console (or `gcloud dataplex entries search "QUERY" --project="$PROJECT_ID"`):

1. Which tables contain **station** data? Which of them is the dashboard's table?
2. A rider asks "where do you keep my e-mail address?". Find **every table with rider e-mails**.

Open the entry of one table: look at its schema, its source system and its *aspects* (technical metadata that was attached automatically).

🤔 A company has 20,000 tables. How does a new analyst find "the official occupancy table" without a catalog?

## 4.3 🧭 Follow the lineage back to the culprit

**Lineage** = which data was made from which, by which job. Google Cloud records it **automatically** for BigQuery jobs (and Dataflow, Composer, Dataproc…). Nobody drew it.

Open `analytics.station_occupancy` in the BigQuery console → **Lineage** tab (or the same entry in Knowledge Catalog). Starting from the dashboard's table, walk **backwards**:

1. Which two tables feed the mart? Which of them brings the **capacity**?
2. Click the arrow (the *process*) into `inventory.stations`: which **job** wrote it, **when**, and **who** ran it?
3. Which **bucket** does the graph show as the source, and which **file** did that job load? (The graph shows the bucket; the job's details name the file.)

Hint: the *process* boxes between the tables have details (job id, time, user). Expand the graph with the **+** on each node.

Look at the culprit in BigQuery:

```sql
SELECT station_id, COUNT(*) AS rows_in_inventory, ARRAY_AGG(capacity) AS capacities
FROM inventory.stations
GROUP BY station_id
HAVING COUNT(*) > 1;
```

## 4.4 ✏️ Business metadata: an aspect type

Technical metadata (columns, types, lineage) is automatic. **Business** metadata isn't: who owns this table? Which domain? Does it contain **personal data**? People add it, with an **aspect type**: a template that every table can carry.

Create the template `ciclova-governance` with three fields: `owner` (text), `domain` (one of `operations`, `customers`, `assets`) and `contains_pii` (yes/no). Fill in the `___`:

```bash
cat > /tmp/ciclova-governance.json <<'EOF'
{
  "name": "ciclova-governance",
  "type": "record",
  "recordFields": [
    {"name": "owner",        "type": "string", "index": 1, "constraints": {"required": true}},
    {"name": "domain",       "type": "enum",   "index": 2,
     "enumValues": [{"name": "operations", "index": 1}, {"name": "___", "index": 2}, {"name": "___", "index": 3}]},
    {"name": "contains_pii", "type": "___",    "index": 3}
  ]
}
EOF

gcloud dataplex aspect-types create ___ \
  --location="$REGION" \
  --metadata-template-file-name=/tmp/ciclova-governance.json \
  --description="Who owns the data, which domain, personal data or not"
```

Hints: the field types are `string`, `enum`, `bool`, `int`, `double`, `datetime`; the domains are in the sentence above.

Now **attach** it, in the console: open the table's entry (Knowledge Catalog → Search, or BigQuery → the table → **Details**) → **Add aspect** (or *Add business metadata*) → `ciclova-governance`. The exact button names change often: explore.

| Table | owner | domain | contains_pii |
|---|---|---|---|
| `cdc_public.riders` | your alias | customers | **true** (name, e-mail, phone) |
| `inventory.stations` | your alias | assets | false |
| `analytics.station_occupancy` | your alias | operations | false |

🤔 Who should fill in `owner` and `contains_pii` in a real company: the data engineer who built the pipeline, or the business team? Why?

## 4.5 🔮 Read the scan: which rules, which rows?

🔮 **Predict** before you look: from what you saw in the mart and the duplicate query, which of the six rules will fail?

```bash
gcloud dataplex datascans jobs list --datascan=inventory-quality --location="$REGION"     # wait for SUCCEEDED
```

Open the results: BigQuery → `inventory.stations` → **Data quality** tab (or **Knowledge Catalog → Data profiling & quality → inventory-quality**). For every failed rule: how many rows fail? Open the rule's **failed rows query** and run it.

🤔 **Discuss: who fixes it?** The contractor, us, or both? And would you rather **find** bad data after it's loaded (like this scan), or **refuse** it before it's loaded?

✅ **Checkpoint:** you can name the file (`inventory_2027-01.csv`), the job (the load job of the holidays) and the rules it breaks, and `cdc_public.riders` carries `contains_pii = true`.

⭐ **Finished early?** [Extras, day 2](extras-day2.md) E1–E4: a glossary, a data profile, search by aspect, your own quality rules.

**Keep everything** from this lab: Lab 5 re-runs the scan, and the final cleanup at the end of the day deletes it.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Not found: Table ...inventory.stations` or `...station_occupancy` | `./scripts/catch-up-day2.sh` didn't finish: run it again (it's safe to run twice). |
| `datascans create`: `PERMISSION_DENIED` or API not enabled | `gcloud services enable dataplex.googleapis.com`, wait a minute, try again. |
| `jobs list` shows nothing | The scan was created but never started: `gcloud dataplex datascans run inventory-quality --location="$REGION"`. |
| The scan job stays `RUNNING` | Normal for 3–5 minutes. `gcloud dataplex datascans jobs list --datascan=inventory-quality --location="$REGION"`. |
| No **Lineage** tab, or an empty graph | Lineage appears a few minutes after the jobs ran. Refresh. Check `gcloud services list --enabled \| grep datalineage`. |
| Search finds nothing | New tables reach the catalog within a few minutes. Search in the right project; try the table name. |
| `aspect-types create`: `Invalid metadata template` | A `___` is still in the file, or a typo in a type name (`bool`, not `boolean`). Recreate the file. |
| `Already exists` for the aspect type or the scan | Fine: you created it before. Go on. |
