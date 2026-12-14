# ⭐ Extras – day 1 (optional, for fast finishers)

Pick any, in any order. None is needed for day 2. **E1–E4 need the database and the stream: do them before the cleanup** (Lab 3.4). E5–E7 need nothing but your head (E7: BigQuery).

```bash
cd 2627-gcp-especificos
source config.env
```

## E1 · How "real time" is it? Measure the delay

Start a rush hour (`gcloud run jobs execute ride-simulator --region="$REGION" --async`) and repeat this in BigQuery every 30 seconds:

```sql
SELECT
  TIMESTAMP_MILLIS(MAX(datastream_metadata.source_timestamp)) AS last_change_in_postgres,
  TIMESTAMP_DIFF(CURRENT_TIMESTAMP(),
                 TIMESTAMP_MILLIS(MAX(datastream_metadata.source_timestamp)), SECOND) AS seconds_behind
FROM cdc_public.stations;
```

- How many seconds behind is BigQuery, typically?
- Which setting explains most of it? (Hint: `datastream/destination_config.json`.) What else adds delay?
- Console: **Datastream → ciclova-cdc → Overview**: find the *Data freshness* chart. Does it agree?
- The operations team says "30 s would be better". What would you change, and what would it cost?

## E2 · Schema changes

Ciclova buys e-bikes. Run block **D** of `sql/04_cdc_playground.sql`: it adds a column `is_electric` **at the end** of `bikes`. A minute later, open the schema of `cdc_public.bikes` in BigQuery: the column is there, and nobody touched BigQuery.

Not every change is that easy: Datastream documents that **dropping, renaming, reordering or retyping** columns may not be detected automatically.

🤔 The app team wants to rename `bikes_available` to `available_bikes` next week. Write the three steps you'd agree with them so that the rebalancing list in BigQuery doesn't break.

## E3 · The history of every station (append-only)

Merge mode shows the **current** state. The planning team wants **every** change, to see how a station fills and empties during the day. A second stream in **append-only** mode writes each insert, update and delete as a **new** row.

One slot per stream: create a second slot in Cloud SQL Studio first:

```sql
SELECT PG_CREATE_LOGICAL_REPLICATION_SLOT('history_slot', 'pgoutput');
```

Compare `datastream/history_source_config.json` and `history_destination_config.json` with the Lab 2 files: what's different?

Then create its dataset (yourself, so that you can delete it later) and the second stream:

```bash
bq --location="$REGION" mk --dataset history_public

gcloud datastream streams create ciclova-history \
  --location="$REGION" --display-name="ciclova-history" \
  --source=ciclova-db-profile --postgresql-source-config=datastream/history_source_config.json \
  --destination=bigquery-profile --bigquery-destination-config=datastream/history_destination_config.json \
  --backfill-all --labels="$LABELS"
gcloud datastream streams update ciclova-history --location="$REGION" --state=RUNNING --update-mask=state
```

With a rush hour running, a few minutes later in BigQuery:

```sql
SELECT TIMESTAMP_MILLIS(datastream_metadata.source_timestamp) AS changed_at,
       datastream_metadata.change_type, bikes_available, docks_available
FROM history_public.stations
WHERE station_id = 11            -- Plaza del Ayuntamiento
ORDER BY changed_at;
```

- How many rows does station 11 have here, and in `cdc_public.stations`?
- What would this table cost after a year, compared with the merge table?

⚠️ The cleanup (Lab 3.4) has commented lines for this stream and its slot. Don't forget them.

## E4 · Watch the stream like an operator

1. **Datastream → ciclova-cdc → Objects**: pick `trips`. When did its backfill finish? Any errors?
2. **Logs** tab: what does Datastream log while everything is fine?
3. Block **C** of the playground: what does `active` mean? What would `active = false` for hours tell you?
4. Which **two** numbers would you alert on in production, and at what threshold?

## E5 · Full copy vs CDC

Fill in the table for Ciclova (275 stations, ~2,200 bikes, 50,000 trips per day):

| | Full copy every 15 minutes | Nightly incremental (`updated_at`) | CDC (Datastream) |
|---|---|---|---|
| Freshness of the rebalancing list | | | |
| Load on the source database | | | |
| GDPR deletes | | | |
| History of changes | | | |
| What can go wrong | | | |

## E6 · Which tool would you choose?

For each case, choose **Datastream → BigQuery**, **Database Migration Service**, **BigQuery federated query** (`EXTERNAL_QUERY`), **Datastream → Cloud Storage → Dataflow**, **Debezium + Kafka**, or **a scheduled batch job**. Justify in one sentence.

1. The city council wants last month's trips per district, once a month.
2. Ciclova moves its self-hosted Postgres to Cloud SQL next month, with minimal downtime.
3. The rebalancing vans need empty and full stations within a minute.
4. An analyst needs to check three trips in Cloud SQL from BigQuery, once.
5. Ciclova's parent company runs on AWS and Azure too, and already operates Kafka.
6. Every return must be enriched (weather at that moment) and sent to BigQuery **and** to the mobile app's search index.

## E7 · A live map in Looker Studio (free)

[Looker Studio](https://lookerstudio.google.com) is free and reads BigQuery directly.

1. **Create → Report → BigQuery** → your project → `cdc_public` → `stations`.
2. Add a field `location` = `CONCAT(latitude, ",", longitude)` and set its type to **Geo → Latitude, Longitude**.
3. Insert a **Google Maps → Bubble map**: location `location`, size `capacity`, colour `bikes_available`.
4. With a rush hour running, refresh the report (**⋮ → Refresh data**) every minute.

Who in Ciclova would use this, and who would rather have the list from R2? (Looker gets its own session later in the course.)
