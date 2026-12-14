# ⭐ Extras – day 2 (optional, for fast finishers)

Pick any, in any order. E1–E4 go with Lab 4 (Knowledge Catalog), E5–E7 with Lab 5 (Eventarc), E8 (Terraform) needs Lab 5 finished. E9 needs Owner rights: one for later. The final cleanup (Lab 5.8) has commented lines for what you create here.

```bash
cd 2627-gcp-especificos
source config.env
```

## E1 · A glossary: what does "occupancy" mean?

Under **Knowledge Catalog → Glossaries**, create a glossary `ciclova` (location `europe-southwest1`) with three terms, each with a one-sentence definition: *Station*, *Capacity*, *Occupancy*. Link *Capacity* to the column `inventory.stations.capacity` and *Occupancy* to `analytics.station_occupancy.occupancy_pct`.

🤔 Is *capacity* the number of docks installed, or the docks **in service** today? Does a station under works count? Your definition must answer this, or two teams will compute two different occupancies (that's exactly what the contractor's duplicate rows did in January).

## E2 · Data profile: what does the data look like?

```bash
gcloud dataplex datascans create data-profile inventory-profile \
  --location="$REGION" \
  --data-source-resource="//bigquery.googleapis.com/projects/$PROJECT_ID/datasets/inventory/tables/stations" \
  --on-demand=true
gcloud dataplex datascans run inventory-profile --location="$REGION"
```

After a few minutes: **Knowledge Catalog → Data profiling & quality → inventory-profile** (or BigQuery → `inventory.stations` → **Data profile**). For every column: null %, distinct values, min/max, distribution.

- Which values of `capacity` and `status` would have warned you about January, without writing a single rule?
- Based on the profile, which rule would you add to `catalog/dq_inventory.yaml`?

## E3 · Search by business metadata: where is personal data?

In **Knowledge Catalog → Search**, filter by your aspect type `ciclova-governance` and find every table where `contains_pii` is true.

🤔 Who in the company needs this search, and when? Think of a rider who asks to have their data deleted (GDPR, day 1 Lab 3.2).

## E4 · Your own quality rules: the trips

`catalog/dq_trips.yaml` has four rules for the replicated trips, including two row conditions. Create a scan with it and start it (adapt the two commands of Lab 4.1, scan name `trips-quality`, table `cdc_public.trips`). Then add **one rule of your own** to the YAML file, update the scan and run it again:

```bash
gcloud dataplex datascans update data-quality trips-quality --location="$REGION" \
  --data-quality-spec-file=catalog/dq_trips.yaml
gcloud dataplex datascans run trips-quality --location="$REGION"
```

## E5 · Eventarc under the hood

Eventarc Standard delivers Pub/Sub events through a Pub/Sub **push subscription** it created for you. Find it:

```bash
SUB=$(gcloud eventarc triggers describe station-inventory-trigger --location="$REGION" \
  --format="value(transport.pubsub.subscription)")
echo "$SUB"
gcloud pubsub subscriptions describe "$SUB" \
  --format="yaml(pushConfig, ackDeadlineSeconds, retryPolicy, messageRetentionDuration)"
```

- `pushConfig.pushEndpoint`: whose URL is it?
- `pushConfig.oidcToken.serviceAccountEmail`: which identity calls the guard? Why does the guard accept it, although it's `--no-allow-unauthenticated`?
- `retryPolicy` and `messageRetentionDuration`: if the guard answered 500 for every event, how often and for how long would Eventarc try again?

Now a **ghost** delivery: announce a file that was never uploaded, and read the guard's log (Lab 5.5 command):

```bash
./scripts/deliver_inventory.sh --announce-only deliveries/ghost.csv
```

🤔 The guard logs a WARNING but answers **200**. Why not 500? What would happen with 500?

## E6 · Fan-out: a second receiver for the same delivery

Operations want a message every time the contractor delivers, whatever the guard decides. Don't touch the guard: add a **second trigger** on the same topic, to a second service.

```bash
gcloud run deploy delivery-notifier \
  --source=services/delivery-notifier \
  --region="$REGION" \
  --service-account="$SA_DEFAULT" \
  --no-allow-unauthenticated \
  --labels="${LABELS},app=delivery-notifier"
```

Write the trigger `inventory-notifier-trigger` yourself (like 5.4, other destination). Wait 2 minutes, deliver December again, then read **both** services' logs (the guard's with the Lab 5.5 command; the notifier's in the console, **Cloud Run → delivery-notifier → Logs**).

🤔 What's the difference with Eventarc **Advanced** (slide "Standard vs Advanced")?

## E7 · 🎯 An audit-log trigger: the label police

Every API call in the project is written to **Cloud Audit Logs**, and Eventarc can turn any entry into an event. `services/label-police/main.py` checks that every **new BigQuery dataset** has the labels `env`, `owner` and `course` (our `$LABELS`), and logs who created it. That's the second part of the live demo.

```bash
gcloud run deploy label-police \
  --source=services/label-police \
  --region="$REGION" \
  --service-account="$SA_DEFAULT" \
  --no-allow-unauthenticated \
  --labels="${LABELS},app=label-police"

gcloud eventarc triggers create dataset-labels-trigger \
  --location="$REGION" \
  --destination-run-service=label-police \
  --destination-run-region="$REGION" \
  --event-filters="type=google.cloud.audit.log.v1.written" \
  --event-filters="serviceName=bigquery.googleapis.com" \
  --event-filters="methodName=google.cloud.bigquery.v2.DatasetService.InsertDataset" \
  --service-account="$SA_DEFAULT"
```

❌ Expected for Editor: the trigger fails. Which identity needs which role this time?

- Detect-and-warn vs **prevent**: how could you **block** unlabelled datasets instead of warning about them?
- If the trigger **was** created (your project has more rights than expected): create a dataset without labels (`bq --location="$REGION" mk --dataset nolabels_test`), read label-police's log a minute later, then delete the dataset and the trigger.

Delete the service when you're done: `gcloud run services delete label-police --region="$REGION" --quiet`.

## E8 · Lab 5 as code: fix the broken Terraform

A colleague turned Lab 5 into Terraform (`terraform/`): bucket, dataset, topic, `inventory-guard` and the Eventarc trigger, all with a `-tf` / `_tf` suffix so nothing clashes with your Lab 5 resources. They were in a hurry: **the configuration has 6 bugs**. Every one of them stops Terraform with an error message: read it, fix the file, run again.

### Prepare

You need Lab 5 finished (its container image is reused) and Terraform from the Terraform session (`terraform -version`).

```bash
gcloud auth application-default login       # Terraform uses these credentials (skip if done in the Terraform session)

cd terraform
cp terraform.tfvars.example terraform.tfvars
gcloud run services describe inventory-guard --region="$REGION" \
  --format="value(spec.template.spec.containers[0].image)"     # paste it as guard_image
echo $SA_DEFAULT                                                # paste it as sa_default
```

Fill in `terraform.tfvars`.

### Fix it

| Step | Command | Finds |
|---|---|---|
| 1 | `terraform init` | (should just work) |
| 2 | `terraform validate` (run it again after every fix: some errors only appear once others are gone) | 4 bugs: the configuration itself is wrong |
| 3 | `terraform apply` | 1 bug: Google Cloud refuses to create a resource |
| 4 | `terraform destroy` (after testing) | 1 bug: Terraform refuses to delete a resource |

`apply` stops at the first failing resource, but everything already created stays in the state: fix and run `apply` again, it continues where it stopped.

Hints, only when stuck:

- **validate:** Terraform tells you the file and the line. Compare names: what is *declared* in `variables.tf` and as a resource, and what is *used*. Is every *required* argument there?
- **dataset:** which characters may a BigQuery dataset ID contain?
- **apply:** you've seen this error before, in Lab 5.3. What did you do then instead? Look up `transport` in the docs of `google_eventarc_trigger`.
- **destroy:** the error tells you exactly which argument to add. Add it, run `terraform apply` once (so the state knows), then `terraform destroy` again.

### Test it

From the repo root, deliver December to **your Terraform copy**:

```bash
cd ..
INVENTORY_BUCKET=$(terraform -chdir=terraform output -raw bucket) TOPIC=station-inventory-tf \
  ./scripts/deliver_inventory.sh data/inventory_2026-12.csv

# after ~30 s (a new trigger may need 2 minutes the first time)
bq query --use_legacy_sql=false 'SELECT COUNT(*) AS stations FROM inventory_tf.stations'
```

🤔 How long did Lab 5 take you by hand, and how long would rebuilding it take now with `terraform apply`? What did doing it by hand teach you that the code hides?

### Destroy it

```bash
terraform -chdir=terraform destroy
```

Bug 6 shows up here. When `destroy` finishes, `gcloud run services list` must no longer show `inventory-guard-tf`.

## E9 · 🔓 Only with Owner rights: the two triggers Editor can't create

**Not possible in your EDEM project** (Editor). Keep it for later: your own project, or a job where you're the project Owner. It's what the recorded demo shows. You need Lab 5's `inventory-guard`, bucket and `inventory` dataset, and E7's `label-police`.

1. **The two grants** a platform team would make once per project:

```bash
GCS_AGENT=$(gcloud storage service-agent --project="$PROJECT_ID")     # the Cloud Storage service agent
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$GCS_AGENT" --role=roles/pubsub.publisher
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$SA_DEFAULT" --role=roles/eventarc.eventReceiver
```

2. **The bucket sends the event itself.** Run Lab 5.3's command again (`inventory-storage-trigger`): this time it works. Wait 2 minutes, then upload a file **without announcing it**:

```bash
gcloud storage cp data/inventory_2027-01.csv "gs://$INVENTORY_BUCKET/deliveries/inventory_2027-01.csv"
```

Read the guard's log (Lab 5.5 command). Which event type arrived? What happened to the file, and what happened to the **second** event, the one for `rejected/inventory_2027-01.csv`?

3. **Any action in the project.** Create E7's trigger `dataset-labels-trigger` (it works now), wait 2 minutes, then create a dataset without labels:

```bash
bq --location="$REGION" mk --dataset "$PROJECT_ID:nolabels_test"
```

A minute later, read label-police's log (Lab 5.5 command with `label-police`): who created it, and which labels are missing? Delete the dataset afterwards (`bq rm -f nolabels_test`).

4. **Clean up, including the grants**: delete both triggers (`gcloud eventarc triggers delete ... --location="$REGION"`), then `remove-iam-policy-binding` with the same members and roles as in step 1.

🤔 With the bucket trigger, the contractor no longer announces anything. What do you gain, and what do you lose? (Think of who decides *when* a delivery is complete, and of a contractor who uploads 10 files that belong together.)

## Team challenge (15 min, if your teacher runs it): a second contractor sends JSON

From February, the bike-lane works contractor delivers the same inventory as **JSON lines** (one station per line). Make it flow through the same topic and get the same protection. Teams of 3; only a goal and a check, the how is up to you.

**Done when:**

1. A good JSON file lands in `inventory.stations`.
2. A bad JSON file ends in `rejected/` with the failed rules in the log.
3. CSV deliveries still work.
4. You can explain one design choice you made.

Hints: a `ce-` attribute or the file extension? One guard or two? Who sets the rules?
