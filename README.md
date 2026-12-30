# PC Price Tracker

Track the price of PC parts over time. A Python script reads prices from product pages, a FastAPI service stores them in PostgreSQL, and a small web dashboard shows current prices and history.

The project started as a command-line tool that saved to a JSON file and was then moved to a database-backed web app.

## Features

- Web dashboard listing tracked parts, with price history for each listing
- REST API with interactive docs at `/docs`
- Price history that adds new records instead of overwriting old ones
- Price checker that is a dry run by default and saves only with `--apply`
- API tests with pytest, run by GitHub Actions on pushes and pull requests to `main`

## How it works

```mermaid
flowchart LR
    UI[Web dashboard] <--> API[FastAPI]
    Script[check_prices.py] <--> API
    Script --> Store[Store product page]
    API <--> DB[(PostgreSQL)]
```

The price checker asks the API for the listings, opens each product page, reads the price from the page's JSON-LD data, and sends it back to the API.

## Tech stack

Python, FastAPI, Uvicorn, PostgreSQL 16, Docker Compose, psycopg 3, httpx, pytest, GitHub Actions, and plain HTML/CSS/JavaScript.

## Getting started

You need Python 3.12 or newer and Docker Desktop. The commands below are for Windows PowerShell. On macOS or Linux, use `python3` in place of `py`.

```powershell
git clone https://github.com/Max-Gignac/PcPriceTracker
cd PcPriceTracker

py -m pip install -r requirements.txt
docker compose up -d
docker compose ps          # wait until the database shows "healthy"
py migrate.py              # imports the starter data from products.json
py -m uvicorn app.main:app --reload
```

Then open:

- Dashboard: http://127.0.0.1:8000/
- API docs: http://127.0.0.1:8000/docs

The database password in `docker-compose.yml` is for local development only. Change it before putting this on a server.

## Checking prices

Keep the server running and use a second terminal.

```powershell
py scripts/check_prices.py            # dry run: shows prices, saves nothing
py scripts/check_prices.py --apply    # saves prices to the database
```

## Adding a part

Open http://127.0.0.1:8000/docs, choose `POST /listings`, click **Try it out**, and send:

```json
{
  "product_name": "Example GPU",
  "category": "GPU",
  "retailer": "Example Store",
  "url": "https://example.com/product-page",
  "price": 999.99
}
```

Use the full product page address, starting with `https://`.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Check that the API can reach the database |
| GET | `/products` | List parts and listings. Filters: `category`, `search`, `in_stock` |
| GET | `/listings/{id}/history` | Price history for a listing |
| POST | `/listings` | Add a listing |
| POST | `/listings/{id}/snapshots` | Record a price |
| DELETE | `/listings/{id}` | Remove a listing and its history |

## Data model

```mermaid
erDiagram
    products ||--o{ listings : "sold as"
    listings ||--o{ price_snapshots : "has history"
```

## Running the tests

```powershell
py -m pytest -v
```

The tests use a fake database connection, so Docker does not need to be running. They check the API's behaviour, not the SQL against a real database.

## Project structure

```
├── app/
│   ├── db.py               # database connection
│   └── main.py             # API endpoints
├── scripts/check_prices.py # price checker
├── static/index.html       # dashboard
├── tests/test_api.py       # API tests
├── .github/workflows/ci.yml
├── docker-compose.yml
├── schema.sql              # database tables
├── migrate.py              # one-time import from products.json
├── products.json           # starter data
└── main.py                 # original command-line version
```

## Limitations and next steps

- Price checks are run by hand. Scheduling them is the next step.
- There are no price-drop alerts yet.
- Only pages with JSON-LD price data can be read, and some stores block automated requests.
- Parser tests using saved sample pages would help catch breakage.
