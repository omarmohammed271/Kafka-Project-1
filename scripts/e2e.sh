#!/usr/bin/env bash
# The whole proof, end to end, with the 3 chaos tests. CI runs this on every push.
#   bash scripts/e2e.sh
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p state logs
rm -f state/cursor.txt

echo "▶ Docker: Kafka ×3 + Postgres"
docker compose up -d kafka-1 kafka-2 kafka-3 orders-db || exit 1
for c in kafka-1 kafka-2 kafka-3 orders-db; do
  until [ "$(docker inspect -f '{{.State.Health.Status}}' $c)" = "healthy" ]; do sleep 3; done
  echo "  $c healthy"
done
bash scripts/topics.sh

echo "▶ The shop's API (30 s head start, so there's a backlog)"
uvicorn sources.shop_api:app --port 8000 > logs/api.log 2>&1 &
api_pid=$!
sleep 30

echo "▶ Chaos 1: kill the producer after flush(), before it saves the cursor"
CRASH_PRODUCER_AFTER_PAGES=2 python -m pipeline.producer > logs/producer-crash.log 2>&1
echo "  producer exit code: $?   (137 = killed on purpose)"
python -m pipeline.producer > logs/producer.log 2>&1 &
producer_pid=$!

echo "▶ Chaos 2: kill the consumer after the Postgres commit, before the offset commit"
CRASH_CONSUMER_AFTER_BATCHES=2 python -m pipeline.consumer > logs/consumer-crash.log 2>&1
echo "  consumer exit code: $?   (137 = killed on purpose)"
python -m pipeline.consumer > logs/consumer.log 2>&1 &
consumer_pid=$!
sleep 20

echo "▶ Chaos 3: a broker dies for 30 s while everything is running"
docker stop kafka-2
sleep 30
docker start kafka-2
sleep 15

echo "▶ Unit tests (the UPSERT runs against the real Postgres)"
pytest || exit 1

echo "▶ The audit"
python -m tools.audit
status=$?

kill $producer_pid $consumer_pid $api_pid 2>/dev/null
exit $status
