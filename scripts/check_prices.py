import json
import re
from decimal import Decimal, InvalidOperation
import httpx

API_BASE = "http://127.0.0.1:8000"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}


def extract_json_ld_offer(html: str) -> tuple[Decimal | None, bool | None]:
    """Pull price and availability from embedded schema.org JSON-LD blocks."""
    pattern = re.compile(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.DOTALL | re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        raw = match.group(1).strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        nodes = data if isinstance(data, list) else [data]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            offers = node.get("offers")
            if isinstance(offers, list):
                offers = offers[0] if offers else None
            if not isinstance(offers, dict):
                continue

            raw_price = offers.get("price")
            availability = str(offers.get("availability", ""))
            price = None
            if raw_price is not None:
                try:
                    price = Decimal(str(raw_price))
                except InvalidOperation:
                    price = None

            in_stock = None
            if "InStock" in availability:
                in_stock = True
            elif "OutOfStock" in availability:
                in_stock = False

            if price is not None and price > 0:
                return price, in_stock

    return None, None


def run_price_check(dry_run: bool = False) -> None:
    with httpx.Client(timeout=15.0, headers=HEADERS, follow_redirects=True) as client:
        res = client.get(f"{API_BASE}/products")
        res.raise_for_status()
        products = res.json().get("products", [])

        

        for row in products:
            listing_id = row.get("listing_id")
            url = row.get("url")
            name = row.get("name")
            retailer = row.get("retailer")

            if not listing_id or not url:
                continue

            
            print(f"Checking [{listing_id}] {name} @ {retailer}...")
            try:
                page = client.get(url)
                page.raise_for_status()
            except httpx.HTTPError as exc:
                print(f"  ! Failed to fetch {url}: {exc}")
                continue

            price, in_stock = extract_json_ld_offer(page.text)
            if price is None:
                print("  - No JSON-LD offer price found (add a retailer-specific parser)")
                continue

            payload = {"price": str(price)}
            if in_stock is not None:
                payload["in_stock"] = in_stock

            if dry_run:
                print(f"  [DRY RUN] Would post snapshot: {payload}")
                continue

            snap_res = client.post(
                f"{API_BASE}/listings/{listing_id}/snapshots",
                json=payload,
            )
            if snap_res.status_code == 201:
                print(f"  + Recorded snapshot: {payload}")
            else:
                print(f"  ! API rejected snapshot ({snap_res.status_code}): {snap_res.text}")
        

import argparse
...
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check listing prices and optionally record snapshots.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="POST snapshots to the API instead of running in dry-run mode.",
    )
    args = parser.parse_args()
    run_price_check(dry_run=not args.apply)

    parser.add_argument(
    "--listing-id",
    type=int,
    nargs="+",
    help="Only check one or more specific listing IDs",
)