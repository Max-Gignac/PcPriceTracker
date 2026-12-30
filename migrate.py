import json
import os
from decimal import Decimal
from pathlib import Path

import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://tracker:tracker_dev_password@localhost:5432/price_tracker",
)
JSON_PATH = Path(__file__).parent / "products.json"


def normalize_entries(raw):
    """Support either a list of product dicts or a dict keyed by product name."""
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        items = []
        for name, value in raw.items():
            if isinstance(value, dict):
                entry = dict(value)
                entry.setdefault("name", name)
                items.append(entry)
        return items
    raise ValueError("Unsupported products.json format")


def migrate():
    if not JSON_PATH.exists():
        raise FileNotFoundError(f"Could not find {JSON_PATH}")

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    entries = normalize_entries(data)

    inserted_products = 0
    inserted_listings = 0
    inserted_snapshots = 0

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            for item in entries:
                name = item.get("name") or item.get("product")
                if not name:
                    continue
                category = item.get("category")

                cur.execute(
                    """
                    INSERT INTO products (name, category)
                    VALUES (%s, %s)
                    ON CONFLICT (name) DO UPDATE
                        SET category = COALESCE(EXCLUDED.category, products.category)
                    RETURNING id, (xmax = 0) AS inserted;
                    """,
                    (name, category),
                )
                product_id, was_inserted = cur.fetchone()
                if was_inserted:
                    inserted_products += 1

                # Handle either nested "listings" list or flat retailer/price fields
                listings = item.get("listings")
                if not listings:
                    listings = [
                        {
                            "retailer": item.get("retailer", "Unknown"),
                            "url": item.get("url"),
                            "price": item.get("price", item.get("current_price", 0)),
                            "in_stock": item.get("in_stock", True),
                            "history": item.get("history", []),
                        }
                    ]

                for lst in listings:
                    retailer = lst.get("retailer", "Unknown")
                    url = lst.get("url")
                    price = Decimal(str(lst.get("price", lst.get("current_price", 0))))
                    in_stock = bool(lst.get("in_stock", True))

                    cur.execute(
                        """
                        INSERT INTO listings (product_id, retailer, url, current_price, in_stock)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (product_id, retailer) DO UPDATE
                            SET url = COALESCE(EXCLUDED.url, listings.url),
                                current_price = EXCLUDED.current_price,
                                in_stock = EXCLUDED.in_stock,
                                last_checked = NOW()
                        RETURNING id, (xmax = 0) AS inserted;
                        """,
                        (product_id, retailer, url, price, in_stock),
                    )
                    listing_id, lst_inserted = cur.fetchone()
                    if lst_inserted:
                        inserted_listings += 1

                    # Only seed snapshots if this listing doesn't have any yet (idempotent)
                    cur.execute(
                        "SELECT COUNT(*) FROM price_snapshots WHERE listing_id = %s;",
                        (listing_id,),
                    )
                    if cur.fetchone()[0] == 0:
                        history = lst.get("history") or []
                        if history:
                            for snap in history:
                                snap_price = Decimal(str(snap["price"]))
                                recorded_at = snap.get("recorded_at") or snap.get("date")
                                if recorded_at:
                                    cur.execute(
                                        """
                                        INSERT INTO price_snapshots (listing_id, price, recorded_at)
                                        VALUES (%s, %s, %s);
                                        """,
                                        (listing_id, snap_price, recorded_at),
                                    )
                                else:
                                    cur.execute(
                                        """
                                        INSERT INTO price_snapshots (listing_id, price)
                                        VALUES (%s, %s);
                                        """,
                                        (listing_id, snap_price),
                                    )
                                inserted_snapshots += 1
                        else:
                            cur.execute(
                                """
                                INSERT INTO price_snapshots (listing_id, price)
                                VALUES (%s, %s);
                                """,
                                (listing_id, price),
                            )
                            inserted_snapshots += 1

        conn.commit()

    print(
        f"Done! New products: {inserted_products}, "
        f"new listings: {inserted_listings}, "
        f"new snapshots: {inserted_snapshots}"
    )


if __name__ == "__main__":
    migrate()