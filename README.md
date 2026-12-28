# OrderFlow · A normal pipeline, built the senior way

An online shop's orders flow from its API into Kafka (3 brokers), and from Kafka into Postgres. Small enough to explain in 20 minutes, and built to survive what really happens in production: the API fails, a broker dies, the producer or the consumer is killed at the worst moment, and some events are garbage.

```mermaid
flowchart LR
    API["🛒 Shop API<br/>/events?after=seq"] --> P["producer.py<br/>acks=all · idempotent<br/>key = order_id"]
    P --> K["🟧 Kafka ×3 (KRaft)<br/>orders.v1 · 6 partitions<br/>RF=3 · min.insync=2"]
    K --> C["consumer.py<br/>manual commit"]
    C -->|"valid → UPSERT<br/>newer version wins"| PG[("🐘 Postgres<br/>orders")]
    C -->|"invalid + reason"| DLQ["☠️ orders.dlq.v1"]
    P -. "cursor saved AFTER flush" .-> S[("state/cursor.txt")]
```

## What makes it senior

| Question a senior asks | Answer in this project |
|---|---|
| What if a broker dies? | `replication-factor=3`, `min.insync.replicas=2`, `acks=all`: one broker down, nothing lost, nothing stops |
| What if Kafka retries a send? | `enable.idempotence=true`: no duplicates, no reordering from retries |
| Are an order's events kept in order? | `key=order_id`: one order, one partition, in order |
| What if the producer dies mid-page? | `flush()` first, cursor second: the page is sent again (at-least-once), never skipped |
| What if the consumer dies after writing? | Offsets are committed only after the Postgres commit: the batch is read again, never skipped |
| Then won't we get duplicates? | `ON CONFLICT (order_id) DO UPDATE ... WHERE excluded.version > orders.version`: reading twice changes nothing. **At-least-once + idempotent sink = effectively once** |
| What about garbage events? | A pydantic contract. Bad events go to `orders.dlq.v1` with the reason in a header. The line never stops |
| How do you know it works? | `tools/audit.py` compares Postgres with the shop, after three chaos tests |

## The proof

`scripts/e2e.sh` (CI runs it on every push) brings up the stack, then:
1. kills the producer between `flush()` and saving the cursor,
2. kills the consumer between the Postgres commit and the offset commit,
3. stops `kafka-2` for 30 seconds while everything runs,

and then runs the audit. From the CI run:

| | |
|---|---:|
| Events in Kafka | 1,238 |
| Duplicate events in Kafka (at-least-once, on purpose) | 113 |
| Orders at the shop | 440 |
| Loaded with their latest version | 439 (the last one's latest event is garbage: it's in the DLQ) |
| Missing · stale · duplicate rows in Postgres | **0 · 0 · 0** |
| Bad events not in the DLQ | **0 of 6** |

## Two branches

| Branch | What |
|---|---|
| `main` | The starting point: `pipeline/producer.py`, `pipeline/consumer.py` and the two test files are **empty**. You write them, following `docs/guide/` |
| `solution` | The finished project. To just run it: `git switch solution` |

## Quick start (Windows PowerShell)

Requirements: Docker Desktop, Python 3.12. If VitalStream is running, stop it first (same container names and ports).

```powershell
git clone https://github.com/omarmohammed271/labsync.git orderflow
cd orderflow
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
docker compose up -d
powershell -ExecutionPolicy Bypass -File scripts/topics.ps1
```

Three terminals (each with the venv active):

```powershell
uvicorn sources.shop_api:app --port 8000     # 1: the shop
python -m pipeline.producer                  # 2: API → Kafka
python -m pipeline.consumer                  # 3: Kafka → Postgres
```

Then, in a fourth one: `python -m tools.audit`.

| UI | URL |
|---|---|
| Kafka UI | http://localhost:8080 |
| Shop API | http://localhost:8000/events?after=0&limit=3 |
| Postgres | `postgresql://shop:shop_pw@localhost:5433/shop` |

## Repository layout

| Path | What |
|---|---|
| `docker-compose.yml` | Kafka ×3 (KRaft), Kafka UI, Postgres |
| `scripts/topics.ps1` · `topics.sh` | Creates `orders.v1` and `orders.dlq.v1` |
| `sources/shop_api.py` | The outside world: the shop's API (orders change, 10% errors, 2% garbage) |
| `pipeline/producer.py` | API → Kafka |
| `pipeline/consumer.py` | Kafka → Postgres + DLQ |
| `infra/orders.sql` | The `orders` table |
| `tools/audit.py` | The proof |
| `scripts/e2e.sh` | Everything + 3 chaos tests + the audit |
| `docs/guide/` | Step-by-step build guide (Arabic) |
| `docs/deck/orderflow-deck.html` | The video's slides: double-click to open |
