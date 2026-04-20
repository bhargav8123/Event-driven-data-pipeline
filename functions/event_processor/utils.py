"""Utility functions for event validation, transformation, and enrichment."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

VALID_EVENT_TYPES = frozenset({
    "login",
    "logout",
    "click",
    "page_view",
    "purchase",
    "add_to_cart",
    "remove_from_cart",
    "search",
    "signup",
})

VALID_DEVICES = frozenset({"mobile", "web", "tablet", "desktop"})

DEVICE_NORMALIZATION = {
    "phone": "mobile",
    "iphone": "mobile",
    "android": "mobile",
    "ipad": "tablet",
    "laptop": "desktop",
    "pc": "desktop",
}

REQUIRED_FIELDS = ("user_id", "event_type", "timestamp", "device")


class EventValidationError(Exception):
    """Raised when an incoming event fails schema or business-rule validation."""


def validate_event(payload: dict) -> dict:
    """Validate the raw event payload against the expected schema.

    Raises:
        EventValidationError: if required fields are missing, types are wrong,
        or values fall outside accepted ranges.
    """
    if not isinstance(payload, dict):
        raise EventValidationError(f"payload must be dict, got {type(payload).__name__}")

    missing = [f for f in REQUIRED_FIELDS if f not in payload or payload[f] is None]
    if missing:
        raise EventValidationError(f"missing required fields: {', '.join(missing)}")

    if not isinstance(payload["user_id"], str) or not payload["user_id"].strip():
        raise EventValidationError("user_id must be a non-empty string")

    event_type = payload["event_type"].lower().strip()
    if event_type not in VALID_EVENT_TYPES:
        raise EventValidationError(
            f"unknown event_type '{event_type}'; accepted: {sorted(VALID_EVENT_TYPES)}"
        )

    _validate_timestamp(payload["timestamp"])

    device = _normalize_device(payload["device"])
    if device not in VALID_DEVICES:
        raise EventValidationError(
            f"unknown device '{payload['device']}'; accepted: {sorted(VALID_DEVICES)}"
        )

    return payload


def transform_event(payload: dict) -> dict:
    """Normalize and reshape the event into the canonical BigQuery row format."""
    ts = _parse_timestamp(payload["timestamp"])

    return {
        "user_id": payload["user_id"].strip(),
        "event_type": payload["event_type"].lower().strip(),
        "event_timestamp": ts.isoformat(),
        "event_date": ts.strftime("%Y-%m-%d"),
        "device": _normalize_device(payload["device"]),
        "location": _sanitize_location(payload.get("location")),
        "metadata": payload.get("metadata"),
    }


def enrich_event(record: dict) -> dict:
    """Add derived fields useful for downstream analytics."""
    ts = datetime.fromisoformat(record["event_timestamp"])

    record["hour_of_day"] = ts.hour
    record["day_of_week"] = ts.strftime("%A")
    record["is_weekend"] = ts.weekday() >= 5
    record["event_category"] = _categorize_event(record["event_type"])

    return record


def build_dedup_id(record: dict) -> str:
    """Generate a deterministic deduplication key from the event's natural key
    (user_id + event_type + event_timestamp)."""
    composite = f"{record['user_id']}|{record['event_type']}|{record['event_timestamp']}"
    return hashlib.sha256(composite.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _validate_timestamp(value: Any) -> None:
    """Ensure the timestamp string is ISO-8601 parseable."""
    try:
        _parse_timestamp(value)
    except (TypeError, ValueError) as exc:
        raise EventValidationError(f"invalid timestamp '{value}': {exc}") from exc


def _parse_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 string into an aware datetime (UTC assumed if naive)."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _normalize_device(raw: str) -> str:
    """Map common device aliases to the canonical set."""
    cleaned = raw.lower().strip()
    return DEVICE_NORMALIZATION.get(cleaned, cleaned)


def _sanitize_location(value: Any) -> str | None:
    """Return a trimmed location string or None."""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


def _categorize_event(event_type: str) -> str:
    """Assign a high-level category for analytic roll-ups."""
    commerce = {"purchase", "add_to_cart", "remove_from_cart"}
    engagement = {"click", "page_view", "search"}
    auth = {"login", "logout", "signup"}

    if event_type in commerce:
        return "commerce"
    if event_type in engagement:
        return "engagement"
    if event_type in auth:
        return "authentication"
    return "other"
