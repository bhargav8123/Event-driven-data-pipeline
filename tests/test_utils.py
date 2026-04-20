"""Unit tests for event validation, transformation, and enrichment utilities."""

import hashlib
import pytest
from functions.event_processor.utils import (
    validate_event,
    transform_event,
    enrich_event,
    build_dedup_id,
    EventValidationError,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def valid_event():
    return {
        "user_id": "user_00042",
        "event_type": "login",
        "timestamp": "2026-04-27T10:15:30+00:00",
        "device": "mobile",
        "location": "New York, US",
    }


@pytest.fixture
def minimal_event():
    return {
        "user_id": "user_00001",
        "event_type": "click",
        "timestamp": "2026-04-27T08:00:00",
        "device": "web",
    }


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

class TestValidation:
    def test_valid_event_passes(self, valid_event):
        result = validate_event(valid_event)
        assert result == valid_event

    def test_missing_required_field(self, valid_event):
        del valid_event["user_id"]
        with pytest.raises(EventValidationError, match="missing required fields"):
            validate_event(valid_event)

    def test_empty_user_id(self, valid_event):
        valid_event["user_id"] = "  "
        with pytest.raises(EventValidationError, match="non-empty string"):
            validate_event(valid_event)

    def test_unknown_event_type(self, valid_event):
        valid_event["event_type"] = "teleport"
        with pytest.raises(EventValidationError, match="unknown event_type"):
            validate_event(valid_event)

    def test_invalid_timestamp(self, valid_event):
        valid_event["timestamp"] = "not-a-date"
        with pytest.raises(EventValidationError, match="invalid timestamp"):
            validate_event(valid_event)

    def test_unknown_device(self, valid_event):
        valid_event["device"] = "smart_fridge"
        with pytest.raises(EventValidationError, match="unknown device"):
            validate_event(valid_event)

    def test_device_alias_normalization(self, valid_event):
        valid_event["device"] = "iPhone"
        result = validate_event(valid_event)
        assert result is not None

    def test_non_dict_payload(self):
        with pytest.raises(EventValidationError, match="payload must be dict"):
            validate_event("not a dict")

    def test_none_field_value(self, valid_event):
        valid_event["event_type"] = None
        with pytest.raises(EventValidationError, match="missing required fields"):
            validate_event(valid_event)


# ---------------------------------------------------------------------------
# Transformation
# ---------------------------------------------------------------------------

class TestTransformation:
    def test_output_shape(self, valid_event):
        result = transform_event(valid_event)
        assert set(result.keys()) == {
            "user_id", "event_type", "event_timestamp", "event_date",
            "device", "location", "metadata",
        }

    def test_event_type_lowercased(self, valid_event):
        valid_event["event_type"] = "LOGIN"
        result = transform_event(valid_event)
        assert result["event_type"] == "login"

    def test_device_normalized(self, valid_event):
        valid_event["device"] = "iPhone"
        result = transform_event(valid_event)
        assert result["device"] == "mobile"

    def test_location_none_when_absent(self, minimal_event):
        result = transform_event(minimal_event)
        assert result["location"] is None

    def test_event_date_format(self, valid_event):
        result = transform_event(valid_event)
        assert result["event_date"] == "2026-04-27"

    def test_naive_timestamp_treated_as_utc(self, minimal_event):
        result = transform_event(minimal_event)
        assert "+00:00" in result["event_timestamp"]


# ---------------------------------------------------------------------------
# Enrichment
# ---------------------------------------------------------------------------

class TestEnrichment:
    def test_enrichment_adds_fields(self, valid_event):
        transformed = transform_event(valid_event)
        enriched = enrich_event(transformed)
        assert "hour_of_day" in enriched
        assert "day_of_week" in enriched
        assert "is_weekend" in enriched
        assert "event_category" in enriched

    def test_event_category_commerce(self, valid_event):
        valid_event["event_type"] = "purchase"
        enriched = enrich_event(transform_event(valid_event))
        assert enriched["event_category"] == "commerce"

    def test_event_category_engagement(self, valid_event):
        valid_event["event_type"] = "click"
        enriched = enrich_event(transform_event(valid_event))
        assert enriched["event_category"] == "engagement"

    def test_event_category_auth(self, valid_event):
        enriched = enrich_event(transform_event(valid_event))
        assert enriched["event_category"] == "authentication"

    def test_weekend_flag(self, valid_event):
        # 2026-04-25 is a Saturday
        valid_event["timestamp"] = "2026-04-25T12:00:00+00:00"
        enriched = enrich_event(transform_event(valid_event))
        assert enriched["is_weekend"] is True


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

class TestDeduplication:
    def test_deterministic(self, valid_event):
        transformed = transform_event(valid_event)
        enriched = enrich_event(transformed)
        id1 = build_dedup_id(enriched)
        id2 = build_dedup_id(enriched)
        assert id1 == id2

    def test_different_events_different_ids(self, valid_event, minimal_event):
        e1 = enrich_event(transform_event(valid_event))
        e2 = enrich_event(transform_event(minimal_event))
        assert build_dedup_id(e1) != build_dedup_id(e2)

    def test_id_is_sha256(self, valid_event):
        enriched = enrich_event(transform_event(valid_event))
        dedup_id = build_dedup_id(enriched)
        assert len(dedup_id) == 64
