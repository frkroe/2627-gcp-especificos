#!/bin/bash
# Lab 5: plays the maintenance contractor. Delivers an inventory file in two steps, exactly like Lab 5.5:
#   1. upload it to the bucket, under deliveries/
#   2. announce it on the Pub/Sub topic `station-inventory` -> Eventarc -> inventory-guard
#
#   ./scripts/deliver_inventory.sh data/inventory_2026-12.csv          # -> deliveries/inventory_2026-12.csv
#   ./scripts/deliver_inventory.sh --announce-only deliveries/ghost.csv # announce a file that was never uploaded
#
# Extras E8 (Terraform copy): override bucket and topic, e.g.
#   INVENTORY_BUCKET=<bucket output> TOPIC=station-inventory-tf ./scripts/deliver_inventory.sh data/inventory_2026-12.csv
set -euo pipefail
: "${INVENTORY_BUCKET:?run 'source config.env' first}"
TOPIC="${TOPIC:-station-inventory}"

if [[ "${1:-}" == "--announce-only" ]]; then
  name="${2:?object name, e.g. deliveries/ghost.csv}"
else
  file="${1:?local file to deliver, e.g. data/inventory_2026-12.csv}"
  name="deliveries/$(basename "$file")"
  gcloud storage cp "$file" "gs://$INVENTORY_BUCKET/$name"
fi

gcloud pubsub topics publish "$TOPIC" --message="{\"bucket\": \"$INVENTORY_BUCKET\", \"name\": \"$name\"}"
echo "Announced gs://$INVENTORY_BUCKET/$name on $TOPIC"
