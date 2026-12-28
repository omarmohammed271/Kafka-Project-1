-- The target table. One row per order: its LATEST version only.
CREATE TABLE IF NOT EXISTS orders (
    order_id     TEXT PRIMARY KEY,          -- the natural key: a duplicate is impossible by design
    customer_id  TEXT          NOT NULL,
    status       TEXT          NOT NULL,
    amount       NUMERIC(12,2) NOT NULL,
    currency     TEXT          NOT NULL,
    version      INTEGER       NOT NULL,    -- bumps on every change of the order
    updated_at   TIMESTAMPTZ   NOT NULL,
    -- lineage: exactly where in Kafka this row came from
    kafka_partition INTEGER    NOT NULL,
    kafka_offset    BIGINT     NOT NULL,
    loaded_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);
