# Lab 5 as code: bucket, dataset, topic, inventory-guard and the Eventarc trigger.
# Every name ends in -tf / _tf, so nothing clashes with what you created by hand in Lab 5.
#
# ⚠️ A colleague wrote this file in a hurry. It does NOT work yet: fix it (extras E8).

locals {
  labels = {
    env        = var.env
    owner      = var.alias
    course     = "edem-mdia"
    managed_by = "terraform"
  }
}

# Where the contractor uploads the inventory files
resource "google_storage_bucket" "inventory_tf" {
  name                        = "${var.project_id}-inventory-drop-tf"
  uniform_bucket_level_access = true
  force_destroy               = true # terraform destroy may delete it even if it still has files
  labels                      = local.labels
}

# Where inventory-guard loads the good inventories
resource "google_bigquery_dataset" "inventory_tf" {
  dataset_id                 = "inventory-tf"
  location                   = var.region
  delete_contents_on_destroy = true
  labels                     = local.labels
}

# Where the contractor announces each delivered file
resource "google_pubsub_topic" "station_inventory_tf" {
  name   = "station-inventory-tf"
  labels = local.labels
}

# The same container as in Lab 5, private (no allUsers invoker)
resource "google_cloud_run_v2_service" "inventory_guard_tf" {
  name     = "inventory-guard-tf"
  location = var.region
  labels   = local.labels

  template {
    service_account = var.sa_default

    containers {
      image = var.guard_image
      env {
        name  = "INVENTORY_TABLE"
        value = "${google_bigquery_dataset.inventory_tf.dataset_id}.stations"
      }
    }
  }
}

# Delivered file -> inventory-guard
resource "google_eventarc_trigger" "station_inventory_tf" {
  name            = "station-inventory-trigger-tf"
  location        = var.region
  service_account = var.sa_default
  labels          = local.labels

  matching_criteria {
    attribute = "type"
    value     = "google.cloud.storage.object.v1.finalized"
  }
  matching_criteria {
    attribute = "bucket"
    value     = google_storage_bucket.inventory_tf.name
  }

  destination {
    cloud_run_service {
      service = google_cloud_run_v2_service.inventory_guard_tf.name
      region  = var.region
    }
  }
}
