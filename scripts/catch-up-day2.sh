#!/bin/bash
# Day 2: everyone runs this once at the start, while we recap day 1. Safe to run twice.
#
#   - enables the APIs of day 2 (Knowledge Catalog = Dataplex, lineage, Eventarc, Cloud Run, ...)
#   - recreates the repository that `gcloud run deploy --source` needs, if it's gone
#   - checks the BigQuery dataset cdc_public from day 1. If it's missing or empty (you missed day 1,
#     Datastream failed, or you deleted it), it loads a snapshot of the same four tables from
#     data/cdc_snapshot/, so both labs work for everybody
#   - replays "the old manual process" of the holidays: somebody uploaded the contractor's December
#     and January inventories to a shared bucket and loaded them into BigQuery by hand
#   - builds the occupancy mart behind the operations dashboard (sql/06_marts.sql)
#
# Requirements: you ran `source config.env` (PROJECT_ID and PROJECT_NUMBER filled in).
set -uo pipefail

: "${PROJECT_ID:?run 'source config.env' first}"
: "${PROJECT_NUMBER:?set PROJECT_NUMBER in config.env, then run 'source config.env'}"
cd "$(dirname "$0")/.."
gcloud config set project "$PROJECT_ID"
HOLIDAY_BUCKET="${PROJECT_ID}-holiday-uploads"

step() { echo; echo "==> $*"; }
exists() { "$@" > /dev/null 2>&1; }
dataset() { exists bq show "$PROJECT_ID:$1" || bq --location="$REGION" mk --dataset "$PROJECT_ID:$1"; }

step "Enabling APIs"
gcloud services enable dataplex.googleapis.com datalineage.googleapis.com eventarc.googleapis.com \
  run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com pubsub.googleapis.com \
  storage.googleapis.com bigquery.googleapis.com

step "Repository for source deploys (cloud-run-source-deploy)"
exists gcloud artifacts repositories describe cloud-run-source-deploy --location="$REGION" ||
  gcloud artifacts repositories create cloud-run-source-deploy --repository-format=docker \
    --location="$REGION" --labels="$LABELS"

step "BigQuery dataset cdc_public (from day 1)"
rows=$(bq query --use_legacy_sql=false --format=csv --quiet \
  'SELECT COUNT(*) FROM cdc_public.stations' 2>/dev/null | tail -n 1)
if [[ "$rows" =~ ^[0-9]+$ && "$rows" -gt 0 ]]; then
  echo "cdc_public.stations has $rows rows: you keep your own data from day 1"
else
  echo "cdc_public is missing or empty: loading the snapshot from data/cdc_snapshot/"
  dataset cdc_public
  load() { bq load --replace --source_format=CSV --skip_leading_rows=1 "cdc_public.$1" "data/cdc_snapshot/$1.csv" "$2"; }
  load stations "station_id:INTEGER,name:STRING,latitude:FLOAT,longitude:FLOAT,capacity:INTEGER,bikes_available:INTEGER,docks_available:INTEGER,status:STRING,updated_at:TIMESTAMP"
  load bikes    "bike_id:INTEGER,station_id:INTEGER,status:STRING,updated_at:TIMESTAMP"
  load riders   "rider_id:INTEGER,full_name:STRING,email:STRING,phone:STRING,plan:STRING,created_at:TIMESTAMP"
  load trips    "trip_id:INTEGER,bike_id:INTEGER,rider_id:INTEGER,start_station_id:INTEGER,start_time:TIMESTAMP,end_station_id:INTEGER,end_time:TIMESTAMP,status:STRING,updated_at:TIMESTAMP"
fi

step "The holidays: inventories uploaded and loaded by hand (December, then January)"
exists gcloud storage buckets describe "gs://$HOLIDAY_BUCKET" ||
  gcloud storage buckets create "gs://$HOLIDAY_BUCKET" --location="$REGION" \
    --uniform-bucket-level-access --labels="$LABELS"
gcloud storage cp data/inventory_2026-12.csv data/inventory_2027-01.csv "gs://$HOLIDAY_BUCKET/"
dataset inventory
for month in 2026-12 2027-01; do
  bq load --replace --source_format=CSV --skip_leading_rows=1 inventory.stations \
    "gs://$HOLIDAY_BUCKET/inventory_$month.csv" \
    "station_id:INTEGER,name:STRING,latitude:FLOAT,longitude:FLOAT,capacity:INTEGER,status:STRING,inspected_on:DATE"
done

step "The operations dashboard's table: analytics.station_occupancy"
dataset analytics
bq query --use_legacy_sql=false --format=pretty < sql/06_marts.sql

step "Done. You can start Lab 4."
