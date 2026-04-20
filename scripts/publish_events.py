"""Publish synthetic user activity events to Pub/Sub for testing and load simulation."""

import argparse
import json
import random
import sys
import time
import uuid
from datetime import datetime, timezone, timedelta

from google.cloud import pubsub_v1

EVENT_TYPES = ["login", "logout", "click", "page_view", "purchase", "add_to_cart", "search", "signup"]
DEVICES = ["mobile", "web", "tablet", "desktop"]
LOCATIONS = [
    "New York, US",
    "San Francisco, US",
    "London, UK",
    "Berlin, DE",
    "Tokyo, JP",
    "Mumbai, IN",
    "São Paulo, BR",
    "Sydney, AU",
    None,
]

USER_POOL_SIZE = 500


def generate_event() -> dict:
    """Create a single randomized event payload."""
    ts = datetime.now(timezone.utc) - timedelta(seconds=random.randint(0, 3600))
    return {
        "user_id": f"user_{random.randint(1, USER_POOL_SIZE):05d}",
        "event_type": random.choice(EVENT_TYPES),
        "timestamp": ts.isoformat(),
        "device": random.choice(DEVICES),
        "location": random.choice(LOCATIONS),
    }


def publish_events(project_id: str, topic_id: str, count: int, delay: float) -> None:
    """Publish `count` events to a Pub/Sub topic with an optional inter-message delay."""
    publisher = pubsub_v1.PublisherClient()
    topic_path = publisher.topic_path(project_id, topic_id)

    futures = []
    for i in range(count):
        event = generate_event()
        data = json.dumps(event).encode("utf-8")
        future = publisher.publish(topic_path, data=data, origin="publish_events_script")
        futures.append(future)

        if (i + 1) % 50 == 0:
            print(f"  published {i + 1}/{count} events")

        if delay > 0:
            time.sleep(delay)

    # wait for all publishes to complete
    results = [f.result() for f in futures]
    print(f"successfully published {len(results)} events to {topic_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish synthetic events to Pub/Sub")
    parser.add_argument("--project", required=True, help="GCP project ID")
    parser.add_argument("--topic", default="user-activity-events", help="Pub/Sub topic name")
    parser.add_argument("--count", type=int, default=100, help="Number of events to publish")
    parser.add_argument("--delay", type=float, default=0.0, help="Seconds between messages")
    args = parser.parse_args()

    publish_events(args.project, args.topic, args.count, args.delay)


if __name__ == "__main__":
    main()
