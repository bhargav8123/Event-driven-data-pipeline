# ---------------------------------------------------------------------------
# BigQuery dataset
# ---------------------------------------------------------------------------
resource "google_bigquery_dataset" "user_activity" {
  dataset_id    = var.bq_dataset_id
  friendly_name = "User Activity Events"
  description   = "Stores processed user activity events from the event-driven pipeline."
  location      = var.region
  labels        = local.labels

  default_partition_expiration_ms = var.bq_data_retention_days > 0 ? var.bq_data_retention_days * 86400000 : null

  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }

  access {
    role          = "READER"
    special_group = "projectReaders"
  }
}

# ---------------------------------------------------------------------------
# Events table — partitioned by day, clustered for common query patterns
# ---------------------------------------------------------------------------
resource "google_bigquery_table" "events" {
  dataset_id          = google_bigquery_dataset.user_activity.dataset_id
  table_id            = var.bq_table_id
  deletion_protection = true
  labels              = local.labels

  description = "Processed user activity events. Partitioned by event_date, clustered by user_id and event_type."

  time_partitioning {
    type  = "DAY"
    field = "event_timestamp"
  }

  clustering = ["user_id", "event_type", "device"]

  schema = jsonencode([
    {
      name        = "user_id"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Unique user identifier"
    },
    {
      name        = "event_type"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Type of user activity (login, click, purchase, etc.)"
    },
    {
      name        = "event_timestamp"
      type        = "TIMESTAMP"
      mode        = "REQUIRED"
      description = "When the event occurred (ISO-8601)"
    },
    {
      name        = "event_date"
      type        = "DATE"
      mode        = "REQUIRED"
      description = "Partition key derived from event_timestamp"
    },
    {
      name        = "device"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Normalized device type"
    },
    {
      name        = "location"
      type        = "STRING"
      mode        = "NULLABLE"
      description = "User-reported location"
    },
    {
      name        = "metadata"
      type        = "STRING"
      mode        = "NULLABLE"
      description = "Arbitrary JSON metadata attached to the event"
    },
    {
      name        = "hour_of_day"
      type        = "INTEGER"
      mode        = "REQUIRED"
      description = "Hour extracted from event_timestamp (0-23)"
    },
    {
      name        = "day_of_week"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Day name (Monday, Tuesday, ...)"
    },
    {
      name        = "is_weekend"
      type        = "BOOLEAN"
      mode        = "REQUIRED"
      description = "Whether the event occurred on Saturday or Sunday"
    },
    {
      name        = "event_category"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "High-level category: commerce, engagement, authentication"
    },
    {
      name        = "dedup_id"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "SHA-256 hash for idempotent deduplication"
    },
    {
      name        = "ingested_at"
      type        = "TIMESTAMP"
      mode        = "REQUIRED"
      description = "Server-side timestamp when the row was written"
    },
    {
      name        = "message_id"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Pub/Sub message ID for traceability"
    }
  ])
}

# ---------------------------------------------------------------------------
# Materialized view — daily activity summary for dashboard consumption
# ---------------------------------------------------------------------------
resource "google_bigquery_table" "daily_summary_view" {
  dataset_id = google_bigquery_dataset.user_activity.dataset_id
  table_id   = "daily_activity_summary"
  labels     = local.labels

  description = "Materialized view aggregating daily event counts by type and device."

  view {
    query          = <<-SQL
      SELECT
        event_date,
        event_type,
        event_category,
        device,
        COUNT(*)            AS event_count,
        COUNT(DISTINCT user_id) AS unique_users
      FROM `${var.project_id}.${var.bq_dataset_id}.${var.bq_table_id}`
      GROUP BY event_date, event_type, event_category, device
    SQL
    use_legacy_sql = false
  }

  depends_on = [google_bigquery_table.events]
}
