variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "Default GCP region for resources"
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod"
  }
}

variable "pubsub_topic_name" {
  description = "Pub/Sub topic for incoming user activity events"
  type        = string
  default     = "user-activity-events"
}

variable "pubsub_subscription_name" {
  description = "Pub/Sub subscription consumed by the Cloud Function"
  type        = string
  default     = "user-activity-events-sub"
}

variable "pubsub_dlq_topic_name" {
  description = "Dead-letter topic for failed messages"
  type        = string
  default     = "user-activity-events-dlq"
}

variable "bq_dataset_id" {
  description = "BigQuery dataset for user activity data"
  type        = string
  default     = "user_activity"
}

variable "bq_table_id" {
  description = "BigQuery table for event records"
  type        = string
  default     = "events"
}

variable "bq_data_retention_days" {
  description = "Partition expiration in days (0 = never expire)"
  type        = number
  default     = 365
}

variable "cloud_function_name" {
  description = "Name of the Cloud Function"
  type        = string
  default     = "event-processor"
}

variable "cloud_function_runtime" {
  description = "Python runtime version for the Cloud Function"
  type        = string
  default     = "python312"
}

variable "cloud_function_memory" {
  description = "Memory allocation for the Cloud Function in MB"
  type        = number
  default     = 256
}

variable "cloud_function_timeout" {
  description = "Timeout for the Cloud Function in seconds"
  type        = number
  default     = 120
}

variable "cloud_function_max_instances" {
  description = "Maximum concurrent instances of the Cloud Function"
  type        = number
  default     = 10
}

variable "cloud_function_min_instances" {
  description = "Minimum warm instances (set >0 to avoid cold starts)"
  type        = number
  default     = 0
}

variable "staging_bucket_name" {
  description = "GCS bucket for staging and function source archives"
  type        = string
  default     = ""
}

variable "pubsub_ack_deadline_seconds" {
  description = "Pub/Sub subscription acknowledgment deadline"
  type        = number
  default     = 60
}

variable "pubsub_max_delivery_attempts" {
  description = "Maximum delivery attempts before routing to DLQ"
  type        = number
  default     = 5
}

variable "pubsub_message_retention" {
  description = "Message retention duration for the subscription"
  type        = string
  default     = "604800s"  # 7 days
}
