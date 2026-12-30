from decimal import Decimal
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from app.db import get_connection

app = FastAPI(title="PC Price Tracker API")


class SnapshotCreate(BaseModel):
    price: Decimal = Field(..., gt=0)
    in_stock: bool | None = None


class ListingCreate(BaseModel):
    product_name: str = Field(..., min_length=1)
    category: str | None = None
    retailer: str = Field(..., min_length=1)
    url: str | None = None
    price: Decimal = Field(..., gt=0)
    in_stock: bool = True


@app.get("/health")
def health():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok;")
            row = cur.fetchone()
    return {"status": "ok", "db": row["ok"]}


@app.get("/products")
def list_products(
    category: str | None = Query(default=None, min_length=1),
    search: str | None = Query(default=None, min_length=1),
    in_stock: bool | None = None,
):
    conditions: list[str] = []
    params: list[object] = []

    if category:
        conditions.append("p.category ILIKE %s")
        params.append(category.strip())

    if search:
        conditions.append("(p.name ILIKE %s OR l.retailer ILIKE %s)")
        pattern = f"%{search.strip()}%"
        params.extend([pattern, pattern])

    if in_stock is not None:
        conditions.append("l.in_stock = %s")
        params.append(in_stock)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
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
        {where_sql}
        ORDER BY p.name, l.retailer;
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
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


@app.post("/listings", status_code=201)
def create_listing(payload: ListingCreate):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO products (name, category)
                VALUES (%s, %s)
                ON CONFLICT (name) DO UPDATE
                    SET category = COALESCE(EXCLUDED.category, products.category)
                RETURNING id, name, category;
                """,
                (payload.product_name.strip(), payload.category),
            )
            product = cur.fetchone()

            cur.execute(
                """
                INSERT INTO listings (product_id, retailer, url, current_price, in_stock)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (product_id, retailer) DO NOTHING
                RETURNING id, product_id, retailer, url, current_price, in_stock, last_checked;
                """,
                (
                    product["id"],
                    payload.retailer.strip(),
                    payload.url,
                    payload.price,
                    payload.in_stock,
                ),
            )
            listing = cur.fetchone()
            if not listing:
                raise HTTPException(
                    status_code=409,
                    detail="Listing for this product and retailer already exists",
                )

            cur.execute(
                """
                INSERT INTO price_snapshots (listing_id, price)
                VALUES (%s, %s)
                RETURNING id, price, recorded_at;
                """,
                (listing["id"], payload.price),
            )
            initial_snapshot = cur.fetchone()

    return {
        "product": product,
        "listing": listing,
        "initial_snapshot": initial_snapshot,
    }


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


@app.delete("/listings/{listing_id}", status_code=204)
def delete_listing(listing_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM listings WHERE id = %s RETURNING id;",
                (listing_id,),
            )
            deleted = cur.fetchone()
            if not deleted:
                raise HTTPException(status_code=404, detail="Listing not found")

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", include_in_schema=False)
def read_dashboard():
    return FileResponse("static/index.html")