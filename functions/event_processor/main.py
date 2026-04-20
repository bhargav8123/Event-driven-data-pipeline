"""Cloud Function entry point for processing user activity events from Pub/Sub."""

import base64
import json
import logging
import os
import hashlib
from datetime import datetime, timezone

from google.cloud import bigquery

try:
    from utils import (
        validate_event,
        transform_event,
        enrich_event,
        build_dedup_id,
        EventValidationError,
    )
except ImportError:
    from functions.event_processor.utils import (
        validate_event,
        transform_event,
        enrich_event,
        build_dedup_id,
        EventValidationError,
    )

logger = logging.getLogger("event_processor")
logger.setLevel(logging.INFO)

PROJECT_ID = os.environ.get("GCP_PROJECT_ID")
DATASET_ID = os.environ.get("BQ_DATASET_ID", "user_activity")
TABLE_ID = os.environ.get("BQ_TABLE_ID", "events")
DEDUP_WINDOW_HOURS = int(os.environ.get("DEDUP_WINDOW_HOURS", "24"))

_bq_client = None


def _get_bq_client() -> bigquery.Client:
    """Lazy-initialize the BigQuery client (avoids credential errors at import time)."""
    global _bq_client
    if _bq_client is None:
        _bq_client = bigquery.Client(project=PROJECT_ID)
    return _bq_client


def process_event(event: dict, context) -> None:
    """Entry point invoked by Pub/Sub push trigger.

    Decodes the incoming message, validates, transforms, enriches, deduplicates,
    and inserts into BigQuery. Raises on transient errors so Cloud Functions
    runtime can retry the invocation.
    """
    message_id = context.event_id if context else "local"
    logger.info(
        json.dumps({
            "severity": "INFO",
            "message": "received_event",
            "message_id": message_id,
        })
    )

    try:
        raw_payload = _decode_pubsub_message(event)
    except (KeyError, ValueError) as exc:
        logger.error(
            json.dumps({
                "severity": "ERROR",
                "message": "decode_failed",
                "error": str(exc),
                "message_id": message_id,
            })
        )
        return  # non-retryable — drop malformed envelope

    try:
        validated = validate_event(raw_payload)
    except EventValidationError as exc:
        logger.warning(
            json.dumps({
                "severity": "WARNING",
                "message": "validation_failed",
                "error": str(exc),
                "raw": raw_payload,
                "message_id": message_id,
            })
        )
        return  # non-retryable

    transformed = transform_event(validated)
    enriched = enrich_event(transformed)

    dedup_id = build_dedup_id(enriched)
    if _is_duplicate(dedup_id):
        logger.info(
            json.dumps({
                "severity": "INFO",
                "message": "duplicate_skipped",
                "dedup_id": dedup_id,
                "message_id": message_id,
            })
        )
        return

    _insert_into_bigquery(enriched, dedup_id, message_id)


def _decode_pubsub_message(event: dict) -> dict:
    """Extract and decode the data payload from a Pub/Sub event envelope."""
    raw_data = base64.b64decode(event["data"]).decode("utf-8")
    return json.loads(raw_data)


def _is_duplicate(dedup_id: str) -> bool:
    """Check BigQuery for an existing row with the same dedup_id within the
    configured deduplication window."""
    query = f"""
        SELECT 1
        FROM `{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}`
        WHERE dedup_id = @dedup_id
          AND ingested_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {DEDUP_WINDOW_HOURS} HOUR)
        LIMIT 1
    """
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("dedup_id", "STRING", dedup_id),
        ]
    )
    results = _get_bq_client().query(query, job_config=job_config).result()
    return results.total_rows > 0


def _insert_into_bigquery(record: dict, dedup_id: str, message_id: str) -> None:
    """Stream-insert a single enriched event row into BigQuery."""
    table_ref = f"{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}"
    row = {
        **record,
        "dedup_id": dedup_id,
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "message_id": message_id,
    }

    errors = _get_bq_client().insert_rows_json(table_ref, [row])
    if errors:
        error_detail = json.dumps(errors)
        logger.error(
            json.dumps({
                "severity": "ERROR",
                "message": "bigquery_insert_failed",
                "errors": error_detail,
                "message_id": message_id,
            })
        )
        raise RuntimeError(f"BigQuery insert failed: {error_detail}")

    logger.info(
        json.dumps({
            "severity": "INFO",
            "message": "event_inserted",
            "dedup_id": dedup_id,
            "message_id": message_id,
        })
    )
