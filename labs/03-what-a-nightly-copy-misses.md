# Lab 3 – What a nightly copy misses

⏱ 30 min, then the **cleanup** together

> 🔎 **Brief.** The finance team asks: "Why pay for CDC? A copy every night is enough." Show them what a nightly copy gets wrong. Then handle the one incident where CDC can take the bike system down.

✅ **Done when:** you can explain, with your own BigQuery results, why an update and a delete reach BigQuery, why a nightly incremental copy would miss them, and why a paused stream is dangerous for the **source** database.

```bash
cd 2627-gcp-especificos
source config.env

# evening rush hour: changes keep flowing while you work
gcloud run jobs execute ride-simulator --region="$REGION" --async --update-env-vars=SCENARIO=evening
```

Keep two tabs open: **Cloud SQL Studio** (source) and **BigQuery Studio** (destination). `sql/04_cdc_playground.sql` (Studio) and `sql/bq_rebalancing.sql` (BigQuery) have the blocks you need. Run **one block at a time**.

## 3.1 A trip's life (UPDATE)

In Cloud SQL Studio, run block **A**: three trips still in progress. Note one `trip_id`.

🔮 **Predict:** in BigQuery, what does that trip look like **now**, and what will it look like in 2 minutes, when the rider has returned the bike? How many rows will BigQuery have for this trip then?

Check with block **R4** in BigQuery (put your `trip_id` in). Run it again 2 minutes later.

## 3.2 GDPR: a rider asks to be forgotten (DELETE)

In Cloud SQL Studio, run block **B1**: the most active rider and their number of trips. Note the `rider_id`.

🔮 **Predict:** after you delete this rider, what will BigQuery show (a) in `riders`, (b) for their trips?

Run block **B2** with your `rider_id`. About a minute later, run block **R5** in BigQuery (with the same `rider_id`).

🤔 **Discuss:** a nightly job copies "all rows with `updated_at` since yesterday". Would it notice that the rider was deleted? Would it notice that their trips lost their `rider_id`? (Look closely at what `ON DELETE SET NULL` does, and does **not** do, to `trips.updated_at`.) What does that mean for a GDPR request?

## 3.3 🚨 Incident: the stream that ate the disk

> **Friday 18:00.** Someone paused the stream "for a quick database maintenance" and went home. The bikes kept rolling all weekend.

Play Friday:

```bash
gcloud datastream streams update ciclova-cdc --location="$REGION" --state=PAUSED --update-mask=state

# the weekend, compressed into 3 busy minutes
gcloud run jobs execute ride-simulator --region="$REGION" --wait \
  --update-env-vars=MINUTES=3,RIDES_PER_MIN=300
```

> **Monday 08:00.** An alert: "ciclova-db: disk usage growing since Friday". BigQuery's rebalancing list hasn't changed since Friday either.

🧭 **Find the cause** using only Cloud SQL Studio. Hint: what did Postgres promise to keep in Lab 2.1? Block **C** of the playground helps.

Answer in pairs:

1. Our database writes a few MB in 3 minutes. A real one writes GBs per hour. What happens after a week?
2. On Cloud SQL, storage **auto-increase** first grows the disk. Why is that only half good news? (Hint: can a disk shrink again?)
3. Which **two numbers** would you put an alert on, so that next Friday doesn't happen again?

**Fix it:** resume the stream, then watch `retained_wal` shrink (block C) and BigQuery catch up (your rebalancing query from 2.7, `seconds_since_last_change`).

```bash
gcloud datastream streams update ciclova-cdc --location="$REGION" --state=RUNNING --update-mask=state
```

👀 **In the console** (a few minutes after the resume: the charts lag behind by 1–3 minutes):

- **Datastream → Streams → ciclova-cdc → Overview**, chart *Data freshness*: what does it show for the time the stream was paused, and right after you resumed it?
- **Cloud SQL → ciclova-db → Overview**, the storage chart: can you see the weekend there?

✅ **Checkpoint:** you can explain your 3.1 and 3.2 results, and you found the cause of the incident with one query.

⭐ **Finished early?** Do the [extras for day 1](extras-day1.md) **now, before the cleanup**: E1–E4 need the database and the stream.

## 3.4 Cleanup (mandatory, together at the end of day 1)

Day 2 is on **18 January**. Cloud SQL and Datastream cost money every hour they exist, and a forgotten slot is exactly the incident from 3.3. Remove the stream **and** its slot, in this order, then the database:

```bash
gcloud datastream streams delete ciclova-cdc --location="$REGION" --quiet
# gcloud datastream streams delete ciclova-history --location="$REGION" --quiet   # (extras E3)
```

In Cloud SQL Studio, run `sql/05_teardown.sql` (uncomment the `history_slot` line if you did E3). The last query must return no rows.

> `pg_drop_replication_slot` fails with `replication slot ... is active for PID ...`? The stream is still disconnecting: wait a minute and run it again.

```bash
gcloud datastream connection-profiles delete ciclova-db-profile --location="$REGION" --quiet
gcloud datastream connection-profiles delete bigquery-profile --location="$REGION" --quiet
gcloud sql instances delete "$SQL_INSTANCE" --quiet

# check: both lists must be empty
gcloud sql instances list
gcloud datastream streams list --location="$REGION"
```

**Keep** the BigQuery dataset `cdc_public` (a few MB, practically free): day 2 builds on it. (`history_public` from E3 can go: `bq rm -r -f history_public`.) The Cloud Run job costs nothing while idle; it is deleted at the end of day 2.
