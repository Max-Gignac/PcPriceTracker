from decimal import Decimal
from fastapi.testclient import TestClient
import app.main as main_module


class FakeCursor:
    def __init__(self, state):
        self.state = state
        self._result = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params=None):
        sql = " ".join(query.split()).upper()
        params = params or ()

        if sql.startswith("SELECT 1 AS OK"):
            self._result = {"ok": 1}
        elif sql.startswith("SELECT P.ID AS PRODUCT_ID"):
            rows = []
            for listing in self.state["listings"].values():
                product = self.state["products"][listing["product_id"]]
                rows.append(
                    {
                        "product_id": product["id"],
                        "name": product["name"],
                        "category": product["category"],
                        "listing_id": listing["id"],
                        "retailer": listing["retailer"],
                        "current_price": listing["current_price"],
                        "in_stock": listing["in_stock"],
                        "url": listing["url"],
                    }
                )
            self._result = rows
        elif sql.startswith("SELECT ID, RETAILER, CURRENT_PRICE FROM LISTINGS"):
            listing = self.state["listings"].get(params[0])
            self._result = (
                {
                    "id": listing["id"],
                    "retailer": listing["retailer"],
                    "current_price": listing["current_price"],
                }
                if listing
                else None
            )
        elif sql.startswith("SELECT ID, PRICE, RECORDED_AT FROM PRICE_SNAPSHOTS"):
            self._result = [
                s for s in self.state["snapshots"] if s["listing_id"] == params[0]
            ]
        elif sql.startswith("INSERT INTO PRODUCTS"):
            name, category = params
            existing = next(
                (p for p in self.state["products"].values() if p["name"] == name),
                None,
            )
            if existing:
                if category is not None:
                    existing["category"] = category
                self._result = dict(existing)
            else:
                pid = self.state["next_product_id"]
                self.state["next_product_id"] += 1
                product = {"id": pid, "name": name, "category": category}
                self.state["products"][pid] = product
                self._result = dict(product)
        elif sql.startswith("INSERT INTO LISTINGS"):
            product_id, retailer, url, price, in_stock = params
            duplicate = any(
                l["product_id"] == product_id and l["retailer"] == retailer
                for l in self.state["listings"].values()
            )
            if duplicate:
                self._result = None
            else:
                lid = self.state["next_listing_id"]
                self.state["next_listing_id"] += 1
                listing = {
                    "id": lid,
                    "product_id": product_id,
                    "retailer": retailer,
                    "url": url,
                    "current_price": price,
                    "in_stock": in_stock,
                    "last_checked": "2026-12-30T00:00:00Z",
                }
                self.state["listings"][lid] = listing
                self._result = dict(listing)
        elif sql.startswith("INSERT INTO PRICE_SNAPSHOTS"):
            listing_id, price = params
            snap = {
                "id": len(self.state["snapshots"]) + 1,
                "listing_id": listing_id,
                "price": price,
                "recorded_at": "2026-12-30T00:00:00Z",
            }
            self.state["snapshots"].append(snap)
            self._result = dict(snap)
        elif sql.startswith("SELECT ID, IN_STOCK FROM LISTINGS"):
            listing = self.state["listings"].get(params[0])
            self._result = (
                {"id": listing["id"], "in_stock": listing["in_stock"]}
                if listing
                else None
            )
        elif sql.startswith("UPDATE LISTINGS"):
            price, in_stock, listing_id = params
            listing = self.state["listings"][listing_id]
            listing["current_price"] = price
            listing["in_stock"] = in_stock
            self._result = None
        elif sql.startswith("DELETE FROM LISTINGS"):
            listing_id = params[0]
            removed = self.state["listings"].pop(listing_id, None)
            self._result = {"id": removed["id"]} if removed else None

    def fetchone(self):
        return self._result

    def fetchall(self):
        return self._result or []


class FakeConnection:
    def __init__(self, state):
        self.state = state

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def cursor(self):
        return FakeCursor(self.state)


def make_client(monkeypatch):
    state = {
        "products": {},
        "listings": {},
        "snapshots": [],
        "next_product_id": 1,
        "next_listing_id": 1,
    }
    monkeypatch.setattr(main_module, "get_connection", lambda: FakeConnection(state))
    return TestClient(main_module.app)


def test_health(monkeypatch):
    client = make_client(monkeypatch)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "db": 1}


def test_listing_lifecycle_and_conflicts(monkeypatch):
    client = make_client(monkeypatch)

    payload = {
        "product_name": "RX 9070 XT",
        "category": "GPU",
        "retailer": "Canada Computers",
        "price": "849.99",
    }
    created = client.post("/listings", json=payload)
    assert created.status_code == 201
    listing_id = created.json()["listing"]["id"]

    duplicate = client.post("/listings", json=payload)
    assert duplicate.status_code == 409

    snap = client.post(
        f"/listings/{listing_id}/snapshots",
        json={"price": "829.99", "in_stock": False},
    )
    assert snap.status_code == 201
    assert Decimal(str(snap.json()["snapshot"]["price"])) == Decimal("829.99")

    history = client.get(f"/listings/{listing_id}/history")
    assert history.status_code == 200
    assert len(history.json()["history"]) == 2

    deleted = client.delete(f"/listings/{listing_id}")
    assert deleted.status_code == 204
    assert client.delete(f"/listings/{listing_id}").status_code == 404


def test_invalid_price_rejected(monkeypatch):
    client = make_client(monkeypatch)
    res = client.post(
        "/listings",
        json={
            "product_name": "Test Part",
            "retailer": "Canada Computers",
            "price": 0,
        },
    )
    assert res.status_code == 422

def test_products_filter_params_passed_to_cursor(monkeypatch):
    client = make_client(monkeypatch)
    captured = {}

    original_execute = FakeCursor.execute

    def spy_execute(self, query, params=None):
        if "SELECT P.ID AS PRODUCT_ID" in " ".join(query.split()).upper():
            captured["query"] = query
            captured["params"] = params
        return original_execute(self, query, params)

    monkeypatch.setattr(FakeCursor, "execute", spy_execute)

    res = client.get(
        "/products",
        params={"category": "GPU", "search": "9070", "in_stock": "true"},
    )
    assert res.status_code == 200
    assert captured["params"] == ["GPU", "%9070%", "%9070%", True]
    assert "ILIKE %s" in captured["query"]