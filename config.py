"""All settings for the Python programs that run on your machine (not in Docker).
Every value can be overridden with an environment variable.
Run every program from the repo root with `python -m ...` so this file is found.
"""

import os

# Kafka: the 3 brokers' EXTERNAL listeners (from your laptop)
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:29092,localhost:39092,localhost:49092")
TOPIC_ORDERS = "orders.v1"
TOPIC_DLQ = "orders.dlq.v1"
CONSUMER_GROUP = "orders-to-postgres"

# The shop's API (fake, sources/shop_api.py)
API_URL = os.getenv("API_URL", "http://localhost:8000")

# The warehouse
DB_DSN = os.getenv("DB_DSN", "postgresql://shop:shop_pw@localhost:5433/shop")

# Where the producer keeps its API cursor
CURSOR_FILE = os.getenv("CURSOR_FILE", "state/cursor.txt")

# Chaos switches, for the proof (unset = normal)
CRASH_PRODUCER_AFTER_PAGES = int(os.getenv("CRASH_PRODUCER_AFTER_PAGES", "0"))
CRASH_CONSUMER_AFTER_BATCHES = int(os.getenv("CRASH_CONSUMER_AFTER_BATCHES", "0"))
