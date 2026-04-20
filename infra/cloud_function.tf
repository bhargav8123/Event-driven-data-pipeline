# ---------------------------------------------------------------------------
# GCS bucket for Cloud Function source archives
# ---------------------------------------------------------------------------
resource "google_storage_bucket" "function_source" {
  name     = coalesce(var.staging_bucket_name, "${var.project_id}-cf-source")
  location = var.region
  labels   = local.labels

  uniform_bucket_level_access = true

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type = "Delete"
    }
  }
}

# ---------------------------------------------------------------------------
# Package the Cloud Function source into a zip archive
# ---------------------------------------------------------------------------
data "archive_file" "function_source" {
  type        = "zip"
  source_dir  = "${path.module}/../functions/event_processor"
  output_path = "${path.module}/.build/event_processor.zip"
}

resource "google_storage_bucket_object" "function_source" {
  name   = "event_processor/${data.archive_file.function_source.output_md5}.zip"
  bucket = google_storage_bucket.function_source.name
  source = data.archive_file.function_source.output_path
}

# ---------------------------------------------------------------------------
# Service account for the Cloud Function
# ---------------------------------------------------------------------------
resource "google_service_account" "event_processor" {
  account_id   = "sa-event-processor"
  display_name = "Event Processor Cloud Function"
  description  = "Service account used by the event-processor Cloud Function"
}

# ---------------------------------------------------------------------------
# Cloud Function (2nd gen)
# ---------------------------------------------------------------------------
resource "google_cloudfunctions2_function" "event_processor" {
  name     = var.cloud_function_name
  location = var.region
  labels   = local.labels

  description = "Processes user activity events from Pub/Sub and loads them into BigQuery."

  build_config {
    runtime     = var.cloud_function_runtime
    entry_point = "process_event"

    source {
      storage_source {
        bucket = google_storage_bucket.function_source.name
        object = google_storage_bucket_object.function_source.name
      }
    }
  }

  service_config {
    max_instance_count    = var.cloud_function_max_instances
    min_instance_count    = var.cloud_function_min_instances
    available_memory      = "${var.cloud_function_memory}M"
    timeout_seconds       = var.cloud_function_timeout
    service_account_email = google_service_account.event_processor.email

    environment_variables = {
      GCP_PROJECT_ID = var.project_id
      BQ_DATASET_ID  = var.bq_dataset_id
      BQ_TABLE_ID    = var.bq_table_id
    }
  }

  event_trigger {
    trigger_region = var.region
    event_type     = "google.cloud.pubsub.topic.v1.messagePublished"
    pubsub_topic   = google_pubsub_topic.user_activity.id

    retry_policy = "RETRY_POLICY_RETRY"
  }

  depends_on = [
    google_project_iam_member.event_processor_bq_editor,
    google_project_iam_member.event_processor_bq_job_user,
  ]
}

# ---------------------------------------------------------------------------
# Cloud Scheduler — periodic heartbeat to verify pipeline liveness
# ---------------------------------------------------------------------------
resource "google_cloud_scheduler_job" "pipeline_heartbeat" {
  name        = "event-pipeline-heartbeat"
  description = "Publishes a heartbeat event every 5 minutes for pipeline health monitoring."
  schedule    = "*/5 * * * *"
  time_zone   = "UTC"
  region      = var.region

  pubsub_target {
    topic_name = google_pubsub_topic.user_activity.id
    data       = base64encode(jsonencode({
      user_id    = "system"
      event_type = "page_view"
      timestamp  = "{{now}}"
      device     = "web"
    }))
  }
}
