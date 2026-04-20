# ---------------------------------------------------------------------------
# IAM bindings for the event-processor service account
# ---------------------------------------------------------------------------

resource "google_project_iam_member" "event_processor_bq_editor" {
  project = var.project_id
  role    = "roles/bigquery.dataEditor"
  member  = "serviceAccount:${google_service_account.event_processor.email}"
}

resource "google_project_iam_member" "event_processor_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.event_processor.email}"
}

resource "google_project_iam_member" "event_processor_pubsub_subscriber" {
  project = var.project_id
  role    = "roles/pubsub.subscriber"
  member  = "serviceAccount:${google_service_account.event_processor.email}"
}

resource "google_project_iam_member" "event_processor_logging" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.event_processor.email}"
}

# Pub/Sub needs permission to publish to the DLQ topic on behalf of the subscription
resource "google_project_iam_member" "pubsub_dlq_publisher" {
  project = var.project_id
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:service-${data.google_project.current.number}@gcp-sa-pubsub.iam.gserviceaccount.com"
}

data "google_project" "current" {
  project_id = var.project_id
}
