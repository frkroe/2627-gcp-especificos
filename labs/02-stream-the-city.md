# Lab 2 – Stream the city into BigQuery

⏱ 45 min

> 🚐 **Brief.** The operations team plans the rebalancing vans in BigQuery, next to weather, events and last year's data. They need the state of every station **within a minute**, without anybody exporting anything and without slowing down the database the bikes depend on. Your tool: **change data capture (CDC)** with Datastream.

✅ **Done when:** `cdc_public` in BigQuery has the four tables, their counts match Cloud SQL within a minute, and you have the rebalancing list on a map.

```bash
cd 2627-gcp-especificos
source config.env
```

## 2.1 ▶ Prepare Postgres for CDC

Datastream needs three things in the source database (slide "Postgres CDC needs three objects"):

| Object | What it is |
|---|---|
| **Publication** | Which tables are published as a stream of changes. |
| **Replication slot** | A bookmark in the write-ahead log for one consumer. Postgres **keeps** every log file the slot hasn't confirmed yet. |
| **Datastream user** | A read-only user with the `REPLICATION` attribute. |

Print the script with **your** Datastream password filled in:

```bash
sed "s/CHANGE_ME/$DS_PASSWORD/" sql/03_datastream_prep.sql
```

Copy the output into **Cloud SQL Studio** (as `postgres`, database `bikeshare`) and run it. The last two queries show 4 published tables and one slot, `datastream_slot`.

## 2.2 ▶ Let Datastream reach the database

Datastream connects from a few fixed public IP addresses per region. We allow **only** those to reach the instance's public IP:

```bash
DS_IPS=$(gcloud datastream locations fetch-static-ips "$REGION" --format="value(staticIps)" | tr ';' ',')
echo "$DS_IPS"          # like 34.x.x.x,35.x.x.x,...  (if empty: gcloud datastream locations fetch-static-ips "$REGION")

gcloud sql instances patch "$SQL_INSTANCE" --authorized-networks="$DS_IPS" --quiet
export SQL_IP=$(gcloud sql instances describe "$SQL_INSTANCE" --format="value(ipAddresses[0].ipAddress)")
echo "$SQL_IP"
```

> 🔒 **IP allowlisting** is the simplest option, not the most private one. In production: **private connectivity** (VPC peering or Private Service Connect), with no public IP on the database at all. That's the Networking session.

## 2.3 ▶ Connection profiles: how to reach the source and the destination

```bash
gcloud datastream connection-profiles create ciclova-db-profile \
  --location="$REGION" \
  --type=postgresql \
  --display-name="ciclova-db (Cloud SQL)" \
  --postgresql-hostname="$SQL_IP" \
  --postgresql-port=5432 \
  --postgresql-database="$DB_NAME" \
  --postgresql-username=datastream \
  --postgresql-password="$DS_PASSWORD" \
  --static-ip-connectivity \
  --labels="$LABELS"

gcloud datastream connection-profiles create bigquery-profile \
  --location="$REGION" \
  --type=bigquery \
  --display-name="BigQuery" \
  --labels="$LABELS"
```

gcloud answers at once (`done: false`), but creating a profile takes **1–2 minutes**, and the Postgres profile **tests the connection** meanwhile. Check until both say `True`:

```bash
gcloud datastream operations list --location="$REGION" \
  --format="table(metadata.target.basename():label=RESOURCE,done,error.message)"
```

A `MESSAGE` next to `ciclova-db-profile`? The connection test failed: see Troubleshooting before going on. Creating the stream before both are `True` fails with `connection profile ... does not exist`.

> 🎯 **In production** the password is stored in Secret Manager and the profile points to it (`--postgresql-secret-manager-stored-password`). Datastream's service agent then needs `secretmanager.secretAccessor` on that secret: a grant our Editor role can't make.

## 2.4 ▶ The stream

Open the two configuration files first:

- `datastream/source_config.json`: which tables, which publication, which slot.
- `datastream/destination_config.json`: one BigQuery dataset per source schema (prefix `cdc_` + schema `public` = `cdc_public`) in Madrid, **merge** mode, and data at most **60 s** stale.

Create the BigQuery dataset **yourself** first. Datastream would create it too, but then only an Owner could delete it later; whoever creates a dataset owns it.

```bash
bq --location="$REGION" mk --dataset cdc_public

gcloud datastream streams create ciclova-cdc \
  --location="$REGION" \
  --display-name="ciclova-cdc" \
  --source=ciclova-db-profile \
  --postgresql-source-config=datastream/source_config.json \
  --destination=bigquery-profile \
  --bigquery-destination-config=datastream/destination_config.json \
  --backfill-all \
  --labels="$LABELS"

# Again gcloud doesn't wait: Datastream checks the source first (2–3 minutes). Repeat until ciclova-cdc says True
gcloud datastream operations list --location="$REGION" \
  --format="table(metadata.target.basename():label=RESOURCE,done,error.message)"

# A new stream is created NOT_STARTED: start it
gcloud datastream streams update ciclova-cdc --location="$REGION" --state=RUNNING --update-mask=state
gcloud datastream streams describe ciclova-cdc --location="$REGION" --format="value(state)"
```

Console: **Datastream → Streams → ciclova-cdc**. Watch the status go to *Running*, then open the **Objects** tab: each table does its **backfill** (a copy of the rows that already exist).

🔮 **Predict** (while the backfill runs): BigQuery has never seen these tables. How will it know their columns and types? And how will it know **which** row to change when station 11 loses a bike?

## 2.5 ▶ Look at the result

After 2–3 minutes, run block **R1** of `sql/bq_rebalancing.sql` in **BigQuery Studio**, and the same counts in Cloud SQL Studio:

```sql
SELECT (SELECT COUNT(*) FROM stations) AS stations, (SELECT COUNT(*) FROM bikes) AS bikes,
       (SELECT COUNT(*) FROM riders) AS riders, (SELECT COUNT(*) FROM trips) AS trips;
```

Open `cdc_public.stations` in the BigQuery console:

- **Schema:** Datastream added a `datastream_metadata` column (`uuid`, `source_timestamp`).
- **Details:** the table has a **primary key** and a **max staleness** of 60 s. That's how merge mode works. Was your prediction right?

## 2.6 ▶ Rush hour

The morning from Lab 1 is probably over. Start another one, so changes keep flowing:

```bash
gcloud run jobs execute ride-simulator --region="$REGION" --async
```

## 2.7 🧭 The rebalancing list, in BigQuery

Write a BigQuery query on `cdc_public.stations` that gives the operations team their to-do list:

- every station that is **empty** (no bike to rent) or **full** (no dock to return a bike),
- with a column `action` that says what the van must do,
- and how many **seconds** ago that station last changed (`updated_at`).

Now put it on a **map**: run block **R3** (it turns latitude/longitude into a `GEOGRAPHY` point) and open the **Visualization** tab of the results: visualisation type **Map**, geography column `location`, data column `state`.

Run R2 again every minute while the rush hour runs: stations appear and disappear from the list, with nobody exporting anything.

🤔 **Discuss:** before CDC, how could the operations team have got this list into BigQuery? What would each option cost the **database**, and how fresh would the list be?

✅ **Checkpoint:** four tables in `cdc_public`, counts that match Cloud SQL within a minute, and a rebalancing list that changes as you watch.

⭐ **Finished early?** [Extras, day 1](extras-day1.md): E1 measure the delay, E7 a Looker Studio map.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `connection profile ... does not exist` when creating the stream | The profiles aren't finished yet: wait until both are `True` (2.3). |
| `The resource is being created and therefore can not be updated yet` | The stream isn't created yet: wait until `ciclova-cdc` is `True` (2.4), then start it. |
| Profile creation fails with a timeout | `gcloud sql instances describe $SQL_INSTANCE --format="value(settings.ipConfiguration.authorizedNetworks)"` must list the Datastream IPs of `$REGION` (2.2). |
| `password authentication failed for user "datastream"` | Password in the script and `$DS_PASSWORD` don't match. In Cloud SQL Studio: `ALTER USER datastream PASSWORD '<value of $DS_PASSWORD>';` |
| `replication slot "datastream_slot" does not exist` | Run only the `SELECT PG_CREATE_LOGICAL_REPLICATION_SLOT(...)` line of `03_datastream_prep.sql` again. Re-running the whole script fails at `already exists`. |
| `permission denied to create replication slot` | The first line of `03_datastream_prep.sql` (`ALTER USER postgres WITH REPLICATION`) was skipped. |
| Profile creation fails with an SSL / encryption error | `gcloud sql instances patch $SQL_INSTANCE --ssl-mode=ALLOW_UNENCRYPTED_AND_ENCRYPTED`, then create the profile again. |
| Stream `FAILED`, or tables appear but stay empty | **Datastream → ciclova-cdc → Objects**: open the table with the error; **Logs** tab for details. |
| `bq mk`: `Dataset ... already exists` | Fine: you created it before. Go on with the stream. |
| `bq ls cdc_public`: not found | The backfill hasn't written yet: wait 2 minutes. Is the stream `RUNNING`? |
| No **Visualization** tab, or no map | Use [BigQuery Geo Viz](https://bigquerygeoviz.appspot.com) with the same R3 query, or skip the map: the list in R2 is what matters. |
