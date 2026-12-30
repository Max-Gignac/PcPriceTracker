from decimal import Decimal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.db import get_connection

app = FastAPI(title="PC Price Tracker API")


class SnapshotCreate(BaseModel):
    price: Decimal = Field(..., gt=0)
    in_stock: bool | None = None


@app.get("/health")
def health():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok;")
            row = cur.fetchone()
    return {"status": "ok", "db": row["ok"]}


@app.get("/products")
def list_products():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    p.id AS product_id,
                    p.name,
                    p.category,
                    l.id AS listing_id,
                    l.retailer,
                    l.current_price,
                    l.in_stock,
                    l.url
                FROM products p
                LEFT JOIN listings l ON l.product_id = p.id
                ORDER BY p.name, l.retailer;
                """
            )
            rows = cur.fetchall()
    return {"products": rows}


@app.get("/listings/{listing_id}/history")
def listing_history(listing_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, retailer, current_price FROM listings WHERE id = %s;",
                (listing_id,),
            )
            listing = cur.fetchone()
            if not listing:
                raise HTTPException(status_code=404, detail="Listing not found")

            cur.execute(
                """
                SELECT id, price, recorded_at
                FROM price_snapshots
                WHERE listing_id = %s
                ORDER BY recorded_at DESC, id DESC;
                """,
                (listing_id,),
            )
            snapshots = cur.fetchall()

    return {"listing": listing, "history": snapshots}


@app.post("/listings/{listing_id}/snapshots", status_code=201)
def create_snapshot(listing_id: int, payload: SnapshotCreate):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, in_stock FROM listings WHERE id = %s;",
                (listing_id,),
            )
            listing = cur.fetchone()
            if not listing:
                raise HTTPException(status_code=404, detail="Listing not found")

            in_stock = listing["in_stock"] if payload.in_stock is None else payload.in_stock

            cur.execute(
                """
                INSERT INTO price_snapshots (listing_id, price)
                VALUES (%s, %s)
                RETURNING id, listing_id, price, recorded_at;
                """,
                (listing_id, payload.price),
            )
            snapshot = cur.fetchone()

            cur.execute(
                """
                UPDATE listings
                SET current_price = %s,
                    in_stock = %s,
                    last_checked = NOW()
                WHERE id = %s;
                """,
                (payload.price, in_stock, listing_id),
            )

    return {"snapshot": snapshot}