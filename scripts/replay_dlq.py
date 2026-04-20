"""Replay messages from the dead-letter queue back to the primary topic."""

import argparse
import json
from google.cloud import pubsub_v1


def replay_dlq(project_id: str, dlq_subscription: str, target_topic: str, max_messages: int) -> None:
    """Pull messages from the DLQ subscription and re-publish them to the target topic."""
    subscriber = pubsub_v1.SubscriberClient()
    publisher = pubsub_v1.PublisherClient()

    sub_path = subscriber.subscription_path(project_id, dlq_subscription)
    topic_path = publisher.topic_path(project_id, target_topic)

    replayed = 0
    while replayed < max_messages:
        response = subscriber.pull(
            request={"subscription": sub_path, "max_messages": min(50, max_messages - replayed)},
            timeout=30,
        )

        if not response.received_messages:
            print("no more messages in DLQ")
            break

        ack_ids = []
        for msg in response.received_messages:
            publisher.publish(topic_path, data=msg.message.data, replayed_from="dlq")
            ack_ids.append(msg.ack_id)
            replayed += 1

        subscriber.acknowledge(request={"subscription": sub_path, "ack_ids": ack_ids})
        print(f"  replayed {replayed} messages")

    print(f"total replayed: {replayed}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay DLQ messages to the primary topic")
    parser.add_argument("--project", required=True, help="GCP project ID")
    parser.add_argument("--dlq-sub", default="user-activity-events-dlq-sub", help="DLQ subscription name")
    parser.add_argument("--topic", default="user-activity-events", help="Target Pub/Sub topic")
    parser.add_argument("--max", type=int, default=1000, help="Max messages to replay")
    args = parser.parse_args()

    replay_dlq(args.project, args.dlq_sub, args.topic, args.max)


if __name__ == "__main__":
    main()
