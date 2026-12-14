# Lab 5 – Automate and guard the delivery

⏱ 50 min · the final cleanup (5.8) is done together at the end of the day

> 🛡️ **Brief.** Lab 4 found the culprit: a bad inventory file, loaded by hand. From now on, nobody loads inventories by hand. The contractor uploads the file and announces it; the announcement is an **event** that calls **`inventory-guard`**, a small service that checks the file against the same rules as the quality scan. A good file is loaded. A bad file never reaches the dashboard.

✅ **Done when:** December's file is loaded, January's file ends up in `rejected/` with the broken rules in the log, and `inventory.stations` is unchanged by it.

```mermaid
flowchart LR
    C["Contractor<br/>(you)"] -- "1 · upload<br/>deliveries/*.csv" --> B[("inventory-drop<br/>bucket")]
    C -- "2 · announce the file" --> T{{"station-inventory<br/>Pub/Sub topic"}}
    T -- "Eventarc trigger<br/>messagePublished" --> G["inventory-guard<br/>Cloud Run"]
    G -- "good: load" --> BQ[("inventory.stations<br/>BigQuery")]
    G -- "bad: move" --> R[("rejected/")]
    B -. "🎯 object.finalized<br/>(blocked for Editor, 5.3)" .-> G
```

```bash
cd 2627-gcp-especificos
source config.env
```

## 5.1 ✏️ Deploy the guard first (it builds for ~3 minutes)

The guard is a Cloud Run **service** (it answers requests), private: only identities allowed to invoke it can call it. Fill in the `___`:

```bash
gcloud run deploy inventory-guard \
  --source=___ \
  --region="$REGION" \
  --service-account="$SA_DEFAULT" \
  --no-allow-unauthenticated \
  --set-env-vars=INVENTORY_TABLE=___ \
  --labels="${LABELS},app=inventory-guard"
```

Hints: the folder with the guard's `Dockerfile`; the table from Lab 4, as `dataset.table`.

While it builds, read `services/inventory-guard/main.py`:

- What does it do with a file that isn't `deliveries/*.csv`?
- What does it do with a file that breaks a rule? Which HTTP code does it answer, and why that one?
- When does it answer **500**?

## 5.2 ✏️ Bucket and topic (second terminal, while it builds)

You know these from earlier sessions. The bucket's name is already in your `config.env`; the topic's name is on the architecture slide.

```bash
cd 2627-gcp-especificos && source config.env

gcloud storage buckets create "gs://___" --location="$REGION" \
  --uniform-bucket-level-access --labels="$LABELS"
gcloud pubsub topics create ___ --labels="$LABELS"
```

## 5.3 🤔 First try: let the bucket send the event itself

The most natural design: Cloud Storage sends an event when a file lands in the bucket, and Eventarc routes it to the guard. No announcement needed.

```bash
gcloud eventarc triggers create inventory-storage-trigger \
  --location="$REGION" \
  --destination-run-service=inventory-guard \
  --destination-run-region="$REGION" \
  --event-filters="type=google.cloud.storage.object.v1.finalized" \
  --event-filters="bucket=$INVENTORY_BUCKET" \
  --service-account="$SA_DEFAULT"
```

❌ Expected: an error. Read it carefully, then discuss with your neighbour: **which identity** is missing **which role**, and why can't **you** fix it?

## 5.4 ✏️ What works: a Pub/Sub trigger, from a spec

Many partner systems announce their deliveries with a message: that's our contractor's way too. A trigger on a Pub/Sub topic needs no extra roles. Write it from this spec:

| Setting | Value |
|---|---|
| Name | `station-inventory-trigger`, in `$REGION` |
| Event type | a message was published on a Pub/Sub topic |
| Topic | the one from 5.2 |
| Destination | Cloud Run service `inventory-guard`, in `$REGION` |
| Identity of the trigger | `$SA_DEFAULT` (it must be allowed to invoke the service: Editor is) |

```bash
gcloud eventarc triggers create station-inventory-trigger \
  --location="$REGION" \
  --destination-run-service=___ \
  --destination-run-region="$REGION" \
  --event-filters="type=___" \
  --transport-topic=___ \
  --service-account="$SA_DEFAULT"
```

Hint: the event type is on the slide "Every event looks the same: CloudEvents" (speaker notes) and in `main.py`'s first lines.

A new trigger can take up to **2 minutes** to deliver events. Check it while you wait:

```bash
gcloud eventarc triggers list --location="$REGION"
```

## 5.5 🔮 The contractor delivers: December, then January

`scripts/deliver_inventory.sh` plays the contractor: it uploads the file to `deliveries/` and announces it on the topic. Open it: two commands. Deliver **December**:

```bash
./scripts/deliver_inventory.sh data/inventory_2026-12.csv
```

After ~30 seconds, read the guard's log and the table:

```bash
gcloud logging read 'resource.type="cloud_run_revision" AND resource.labels.service_name="inventory-guard" AND jsonPayload.message:*' \
  --freshness=10m --limit=10 --format="value(timestamp,jsonPayload.message)"

bq query --use_legacy_sql=false \
  'SELECT COUNT(*) AS total_rows, COUNT(DISTINCT station_id) AS stations FROM inventory.stations'
```

Nobody ran a load command: the announcement **was** the trigger.

🔮 **Predict:** now the contractor delivers **January** (the file from Lab 4). What will the guard log, where will the file end up, and what will `inventory.stations` contain afterwards? Write it down, then:

```bash
./scripts/deliver_inventory.sh data/inventory_2027-01.csv
```

Check with the two commands above, and:

```bash
gcloud storage ls --recursive "gs://$INVENTORY_BUCKET/"
```

## 5.6 🔮 The same delivery twice

Eventarc delivers each event **at least once**: the same announcement can arrive twice (and contractors send files twice, too).

🔮 **Predict:** what happens if December arrives again? Is it harmful? And what would happen if the guard loaded with `WRITE_APPEND` instead of `WRITE_TRUNCATE`?

```bash
./scripts/deliver_inventory.sh data/inventory_2026-12.csv
```

Check the log and the row count again.

## 5.7 🤔 Close the loop

The table holds December's good inventory again. Run the Lab 4 quality scan again, and rebuild the dashboard's table:

```bash
gcloud dataplex datascans run inventory-quality --location="$REGION"
bq query --use_legacy_sql=false < sql/06_marts.sql
```

The mart query must return **no** station above 100 % and none without occupancy. A few minutes later, the scan's new job **passes** (BigQuery → `inventory.stations` → **Data quality**).

🤔 **Discuss:** the guard checks every file **at ingestion**; the scan checks the table **at rest**. If we have the guard, why keep the scan? And the other way round?

✅ **Checkpoint:** December is loaded, January is in `rejected/` with its broken rules in the log, the table still has 275 stations, and the scan passes.

⭐ **Finished early?** [Extras, day 2](extras-day2.md) E5–E8: look under the hood of the trigger, a second receiver for the same event, an audit-log trigger, and the whole lab as Terraform.

## 5.8 Final cleanup (mandatory, together at the end of the day)

We do this together at the end of the session, **after** the walkthrough and the extras. Delete everything from GCP Específicos. Did the extras? Uncomment the lines marked *(extras)*. Did E8 (Terraform)? Run `terraform -chdir=terraform destroy` **first**.

```bash
source config.env

# Eventarc and Cloud Run
gcloud eventarc triggers delete station-inventory-trigger --location="$REGION" --quiet
gcloud eventarc triggers delete inventory-storage-trigger --location="$REGION" --quiet   # "not found" is fine (5.3 should have failed)
gcloud run services delete inventory-guard --region="$REGION" --quiet
gcloud run jobs delete ride-simulator --region="$REGION" --quiet                       # day 1; "not found" is fine
# gcloud eventarc triggers delete inventory-notifier-trigger --location="$REGION" --quiet   # (extras E6)
# gcloud run services delete delivery-notifier --region="$REGION" --quiet                    # (extras E6)
# gcloud run services delete label-police --region="$REGION" --quiet                         # (extras E7)
# gcloud eventarc triggers delete dataset-labels-trigger --location="$REGION" --quiet     # (extras E7, only if it was created)

# Pub/Sub and Cloud Storage
gcloud pubsub topics delete station-inventory
gcloud storage rm --recursive "gs://$INVENTORY_BUCKET" "gs://${PROJECT_ID}-holiday-uploads"

# Knowledge Catalog
gcloud dataplex datascans delete inventory-quality --location="$REGION" --quiet
# gcloud dataplex datascans delete inventory-profile --location="$REGION" --quiet   # (extras E2)
# gcloud dataplex datascans delete trips-quality --location="$REGION" --quiet       # (extras E4)

# BigQuery
bq rm -r -f cdc_public
bq rm -r -f inventory
bq rm -r -f analytics

# the aspect type (after the datasets: their tables no longer carry it)
gcloud dataplex aspect-types delete ciclova-governance --location="$REGION" --quiet

# images and source code uploaded for the builds (created by Google for `--source` deploys)
gcloud artifacts repositories delete cloud-run-source-deploy --location="$REGION" --quiet
gcloud storage rm --recursive "gs://run-sources-${PROJECT_ID}-${REGION}"
```

Did the glossary in E1? Delete it in the console: **Knowledge Catalog → Glossaries**.

Check that nothing is left: `gcloud run services list`, `gcloud run jobs list`, `gcloud eventarc triggers list --location=$REGION`, `bq ls`, `gcloud sql instances list` (empty since day 1).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `The artifact repository provided does not exist` | Run `./scripts/catch-up-day2.sh` (it creates `cloud-run-source-deploy`), then deploy again. |
| Nothing in the guard's log after delivering | Wait 2 minutes after creating the trigger, then deliver again. `gcloud eventarc triggers describe station-inventory-trigger --location=$REGION`. |
| `403` in the guard's request log | The trigger's service account can't invoke the service: the trigger must use `--service-account="$SA_DEFAULT"`. |
| Guard logs `does not exist` | The announced file isn't in the bucket: `gcloud storage ls gs://$INVENTORY_BUCKET/deliveries/`. Did the upload fail? |
| Guard logs `Not found: Dataset ... inventory` | Run `./scripts/catch-up-day2.sh`, then deliver again. |
| `gcloud logging read` shows nothing | Logs take ~30 s. Console: **Cloud Run → inventory-guard → Logs**. |
| `bq rm`: `Access Denied ... bigquery.datasets.delete` on `cdc_public` | Datastream created that dataset on day 1 (you skipped the `bq mk` in Lab 2.4), so only an Owner can delete it. Leave it: it costs practically nothing. Tell your teacher. |
