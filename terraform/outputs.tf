output "bucket" {
  description = "Inventory bucket: use it as INVENTORY_BUCKET to deliver files"
  value       = google_storage_bucket.inventory.name
}

output "topic" {
  description = "Topic where deliveries are announced"
  value       = google_pubsub_topic.station_inventory_tf.name
}

output "guard_url" {
  description = "URL of inventory-guard-tf (private)"
  value       = google_cloud_run_v2_service.inventory_guard_tf.uri
}
