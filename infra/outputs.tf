output "pubsub_topic_id" {
  description = "Full resource ID of the user-activity Pub/Sub topic"
  value       = google_pubsub_topic.user_activity.id
}

output "pubsub_dlq_topic_id" {
  description = "Full resource ID of the dead-letter Pub/Sub topic"
  value       = google_pubsub_topic.user_activity_dlq.id
}

output "bigquery_dataset_id" {
  description = "BigQuery dataset ID"
  value       = google_bigquery_dataset.user_activity.dataset_id
}

output "bigquery_table_id" {
  description = "Fully qualified BigQuery table reference"
  value       = "${google_bigquery_dataset.user_activity.project}:${google_bigquery_dataset.user_activity.dataset_id}.${google_bigquery_table.events.table_id}"
}

output "cloud_function_uri" {
  description = "HTTPS URI of the deployed Cloud Function"
  value       = google_cloudfunctions2_function.event_processor.service_config[0].uri
}

output "cloud_function_service_account" {
  description = "Service account email used by the Cloud Function"
  value       = google_service_account.event_processor.email
}

output "function_source_bucket" {
  description = "GCS bucket storing Cloud Function source archives"
  value       = google_storage_bucket.function_source.name
}
