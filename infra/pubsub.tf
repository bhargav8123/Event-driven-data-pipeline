# ---------------------------------------------------------------------------
# Primary Pub/Sub topic — ingestion endpoint for all user activity events
# ---------------------------------------------------------------------------
resource "google_pubsub_topic" "user_activity" {
  name   = var.pubsub_topic_name
  labels = local.labels

  message_retention_duration = "86400s"

  schema_settings {
    encoding = "JSON"
  }
}

# ---------------------------------------------------------------------------
# Dead-letter topic — receives messages that exceed max delivery attempts
# ---------------------------------------------------------------------------
resource "google_pubsub_topic" "user_activity_dlq" {
  name   = var.pubsub_dlq_topic_name
  labels = local.labels

  message_retention_duration = "604800s"  # 7 days
}

# ---------------------------------------------------------------------------
# Subscription for the Cloud Function (push-based via eventarc is configured
# in cloud_function.tf; this pull subscription exists for monitoring / replay)
# ---------------------------------------------------------------------------
resource "google_pubsub_subscription" "user_activity_sub" {
  name  = var.pubsub_subscription_name
  topic = google_pubsub_topic.user_activity.id

  ack_deadline_seconds       = var.pubsub_ack_deadline_seconds
  message_retention_duration = var.pubsub_message_retention
  retain_acked_messages      = false

  expiration_policy {
    ttl = ""  # never expire
  }

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.user_activity_dlq.id
    max_delivery_attempts = var.pubsub_max_delivery_attempts
  }

  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }

  labels = local.labels
}

# ---------------------------------------------------------------------------
# DLQ subscription (pull) — for manual inspection and replay
# ---------------------------------------------------------------------------
resource "google_pubsub_subscription" "user_activity_dlq_sub" {
  name  = "${var.pubsub_dlq_topic_name}-sub"
  topic = google_pubsub_topic.user_activity_dlq.id

  ack_deadline_seconds       = 60
  message_retention_duration = "604800s"

  expiration_policy {
    ttl = ""
  }

  labels = local.labels
}
