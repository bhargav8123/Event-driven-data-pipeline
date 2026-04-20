# GCP Event-Driven Data Pipeline

A production-grade, event-driven data pipeline built on Google Cloud Platform that ingests, processes, and stores user activity events for real-time analytics.

## Problem Statement

Modern applications generate millions of user interaction events (logins, clicks, purchases) that need to be captured, validated, and stored reliably for analytics. This pipeline provides:

- **Real-time ingestion** via Pub/Sub with guaranteed delivery
- **Serverless processing** with automatic scaling
- **Analytics-ready storage** in BigQuery with partitioning and clustering
- **Built-in reliability** through dead-letter queues, deduplication, and retries

## Architecture

```
┌──────────────┐     ┌──────────────┐     ┌───────────────────┐     ┌──────────────┐
│  Event       │     │  Cloud       │     │  Cloud Function   │     │  BigQuery    │
│  Producers   │────▶│  Pub/Sub     │────▶│  (event_processor)│────▶│  (partitioned│
│  (apps/IoT)  │     │  Topic       │     │                   │     │   + clustered)│
└──────────────┘     └──────┬───────┘     └────────┬──────────┘     └──────────────┘
                            │                      │
                            │ max retries          │ errors
                            ▼                      │
                     ┌──────────────┐              │
                     │  Dead Letter │◀─────────────┘
                     │  Queue (DLQ) │
                     └──────────────┘

  ┌─────────────────┐
  │ Cloud Scheduler  │───── heartbeat ─────▶ Pub/Sub Topic
  └─────────────────┘
```

## Tech Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| Ingestion | Cloud Pub/Sub |
| Processing | Cloud Functions (2nd gen) |
| Storage | BigQuery (partitioned + clustered) |
| IaC | Terraform |
| CI/CD | GitHub Actions |
| Linting | Ruff |
| Testing | pytest |

## Project Structure

```
gcp-event-driven-data-pipeline/
├── functions/
│   └── event_processor/
│       ├── main.py              # Cloud Function entry point
│       ├── utils.py             # Validation, transformation, enrichment
│       └── requirements.txt     # Runtime dependencies
├── infra/
│   ├── main.tf                  # Provider and backend config
│   ├── variables.tf             # Input variables
│   ├── outputs.tf               # Output values
│   ├── pubsub.tf                # Pub/Sub topic, subscription, DLQ
│   ├── bigquery.tf              # Dataset, table, view
│   ├── cloud_function.tf        # Function deployment, scheduler
│   ├── iam.tf                   # Service account and IAM bindings
│   └── terraform.tfvars.example # Example variable values
├── scripts/
│   ├── publish_events.py        # Synthetic event publisher
│   └── replay_dlq.py            # Dead-letter queue replay tool
├── tests/
│   ├── test_utils.py            # Unit tests for utils module
│   └── test_main.py             # Unit tests for entry point
├── queries/
│   └── analytics.sql            # Sample BigQuery analytics queries
├── data/
│   └── sample_events.json       # Sample event payloads
├── .github/workflows/
│   └── ci-cd.yaml               # CI/CD pipeline
├── pyproject.toml               # Python project config
├── pytest.ini                   # Test runner config
├── ruff.toml                    # Linter config
├── .gitignore
├── LICENSE
└── README.md
```

## Setup Instructions

### Prerequisites

- Google Cloud SDK (`gcloud`) installed and authenticated
- Terraform >= 1.5
- Python >= 3.12
- A GCP project with billing enabled

### 1. Clone and Configure

```bash
git clone https://github.com/your-org/gcp-event-driven-data-pipeline.git
cd gcp-event-driven-data-pipeline

# Copy and edit Terraform variables
cp infra/terraform.tfvars.example infra/terraform.tfvars
# Edit infra/terraform.tfvars with your project ID
```

### 2. Enable Required GCP APIs

```bash
gcloud services enable \
  pubsub.googleapis.com \
  cloudfunctions.googleapis.com \
  cloudbuild.googleapis.com \
  cloudscheduler.googleapis.com \
  bigquery.googleapis.com \
  run.googleapis.com \
  eventarc.googleapis.com
```

### 3. Create Terraform State Bucket

```bash
gsutil mb -l us-central1 gs://tf-state-event-pipeline
gsutil versioning set on gs://tf-state-event-pipeline
```

### 4. Deploy Infrastructure

```bash
cd infra
terraform init
terraform plan
terraform apply
```

### 5. Install Python Dependencies (Local Development)

```bash
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"
```

### 6. Run Tests

```bash
pytest tests/ -v
```

## Testing the Pipeline

### Publish Sample Events

```bash
# Publish 100 random events
python scripts/publish_events.py --project YOUR_PROJECT_ID --count 100

# Publish with delay between messages
python scripts/publish_events.py --project YOUR_PROJECT_ID --count 50 --delay 0.1
```

### Publish from Sample Data

```bash
# Using gcloud directly
cat data/sample_events.json | python -c "
import json, sys, subprocess
for event in json.load(sys.stdin):
    subprocess.run([
        'gcloud', 'pubsub', 'topics', 'publish', 'user-activity-events',
        '--message', json.dumps(event)
    ])
"
```

### Verify in BigQuery

```bash
bq query --use_legacy_sql=false \
  'SELECT COUNT(*) as total FROM user_activity.events WHERE event_date = CURRENT_DATE()'
```

## Sample BigQuery Queries

See [`queries/analytics.sql`](queries/analytics.sql) for the full set. Highlights:

**Daily Active Users:**
```sql
SELECT event_date, COUNT(DISTINCT user_id) AS dau
FROM `your_project.user_activity.events`
WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY event_date ORDER BY event_date;
```

**Conversion Funnel:**
```sql
WITH ue AS (
  SELECT user_id, ARRAY_AGG(DISTINCT event_type) AS types
  FROM `your_project.user_activity.events`
  WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
  GROUP BY user_id
)
SELECT
  COUNTIF('page_view' IN UNNEST(types)) AS viewed,
  COUNTIF('add_to_cart' IN UNNEST(types)) AS carted,
  COUNTIF('purchase' IN UNNEST(types)) AS purchased
FROM ue;
```

## Failure Handling

| Failure Mode | Mitigation |
|---|---|
| Malformed Pub/Sub envelope | Logged and dropped (non-retryable) |
| Event validation failure | Logged with payload details, dropped |
| BigQuery insert error | Exception raised → Cloud Functions retries |
| Duplicate messages | SHA-256 dedup ID checked against 24h window |
| Repeated failures (5x) | Message routed to dead-letter queue |
| DLQ accumulation | `scripts/replay_dlq.py` for manual replay |

### Retry Flow

1. Cloud Function raises an exception on transient errors
2. Pub/Sub redelivers with exponential backoff (10s → 600s)
3. After 5 failed attempts, the message moves to the DLQ
4. Engineers can inspect and replay DLQ messages

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/ci-cd.yaml`) runs:

1. **Lint** — `ruff check` and `ruff format --check`
2. **Test** — `pytest` unit tests
3. **Terraform Validate** — `terraform validate` and `terraform fmt -check`
4. **Deploy** — Deploys to GCP on push to `main` (requires secrets)

### Required GitHub Secrets

| Secret | Description |
|---|---|
| `GCP_PROJECT_ID` | Your GCP project ID |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | Workload Identity Federation provider |
| `GCP_DEPLOY_SA` | Service account email for deployment |

## Future Improvements

- [ ] Add Dataflow for streaming transformations at higher throughput
- [ ] Implement schema registry (Protobuf) for event contracts
- [ ] Add Looker Studio dashboards connected to BigQuery views
- [ ] Implement event replay from Cloud Storage staging layer
- [ ] Add alerting via Cloud Monitoring for DLQ depth and latency
- [ ] Multi-region deployment for disaster recovery
- [ ] Add data quality checks with Great Expectations
- [ ] Implement CDC (Change Data Capture) for user profile updates

## License

MIT — see [LICENSE](LICENSE).
