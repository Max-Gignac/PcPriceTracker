CREATE TABLE IF NOT EXISTS products (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    category    TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS listings (
    id             SERIAL PRIMARY KEY,
    product_id     INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    retailer       TEXT NOT NULL,
    url            TEXT,
    current_price  NUMERIC(10, 2) NOT NULL,
    in_stock       BOOLEAN NOT NULL DEFAULT TRUE,
    last_checked   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (product_id, retailer)
);

CREATE TABLE IF NOT EXISTS price_snapshots (
    id          SERIAL PRIMARY KEY,
    listing_id  INTEGER NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    price       NUMERIC(10, 2) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_snapshots_listing_time
    ON price_snapshots (listing_id, recorded_at DESC);