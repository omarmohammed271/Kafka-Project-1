#!/usr/bin/env bash
# Same as topics.ps1, for Linux/macOS and CI.
set -euo pipefail
kt="/opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:9092 --if-not-exists --create --replication-factor 3"
docker exec kafka-1 bash -c "$kt --topic orders.v1 --partitions 6 --config min.insync.replicas=2"
docker exec kafka-1 bash -c "$kt --topic orders.dlq.v1 --partitions 1 --config retention.ms=2592000000"
docker exec kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:9092 --list
