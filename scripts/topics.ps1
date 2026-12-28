# Creates the OrderFlow topics. Safe to run many times (--if-not-exists).
#   powershell -ExecutionPolicy Bypass -File scripts/topics.ps1
$kt = "/opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:9092 --if-not-exists --create --replication-factor 3"

# name | partitions | extra config
$topics = @(
  @("orders.v1",     6, "--config min.insync.replicas=2"),          # key = order_id
  @("orders.dlq.v1", 1, "--config retention.ms=2592000000")         # 30 days, for a human to review
)

foreach ($t in $topics) {
  docker exec kafka-1 bash -c "$kt --topic $($t[0]) --partitions $($t[1]) $($t[2])"
}
docker exec kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:9092 --list
