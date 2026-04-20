"""Unit tests for the Cloud Function entry point."""

import base64
import json
import types
from unittest.mock import MagicMock, patch

import pytest
from functions.event_processor.main import process_event


@pytest.fixture
def pubsub_event():
    """Simulate a Pub/Sub push event envelope."""
    payload = {
        "user_id": "user_00042",
        "event_type": "login",
        "timestamp": "2026-04-27T10:15:30+00:00",
        "device": "mobile",
        "location": "New York, US",
    }
    return {"data": base64.b64encode(json.dumps(payload).encode("utf-8"))}


@pytest.fixture
def context():
    ctx = types.SimpleNamespace()
    ctx.event_id = "test-message-001"
    return ctx


class TestProcessEvent:
    @patch("functions.event_processor.main._insert_into_bigquery")
    @patch("functions.event_processor.main._is_duplicate", return_value=False)
    def test_successful_processing(self, mock_dedup, mock_insert, pubsub_event, context):
        process_event(pubsub_event, context)
        mock_insert.assert_called_once()

    @patch("functions.event_processor.main._insert_into_bigquery")
    @patch("functions.event_processor.main._is_duplicate", return_value=True)
    def test_duplicate_skipped(self, mock_dedup, mock_insert, pubsub_event, context):
        process_event(pubsub_event, context)
        mock_insert.assert_not_called()

    def test_malformed_envelope_does_not_raise(self, context):
        process_event({"data": "not-base64!!!"}, context)

    def test_invalid_event_does_not_raise(self, context):
        bad_payload = {"user_id": "u1", "event_type": "invalid_type", "timestamp": "2026-01-01", "device": "web"}
        event = {"data": base64.b64encode(json.dumps(bad_payload).encode("utf-8"))}
        process_event(event, context)

    @patch("functions.event_processor.main._insert_into_bigquery", side_effect=RuntimeError("BQ error"))
    @patch("functions.event_processor.main._is_duplicate", return_value=False)
    def test_bigquery_error_propagates(self, mock_dedup, mock_insert, pubsub_event, context):
        with pytest.raises(RuntimeError, match="BQ error"):
            process_event(pubsub_event, context)
