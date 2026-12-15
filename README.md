# ENCORE API (mock)

Dummy FastAPI service that serves the NPJ (NP Marine Japan) master data, for local testing of the FAX → ENCORE order intake. DMM reads it as an `api` target source.

The data is the sample master data the Japan team sent in `MicroSteps_FAX_to_ENCORE_Field_Mapping.xlsx`. It is only a sample of the real masters. `scripts/import_excel.py` turns the Excel sheets into the JSON files in `app/data/`.

All endpoints require an `X-API-Key` header (`API_KEY` env, default `changeme`).

## Endpoints

| Method | Path | Data |
|--------|------|------|
| GET | `/customers` | `customers.json` (sheet Customer) |
| GET | `/vessels` | `vessels.json` (sheet Vessel) |
| GET | `/ship-to` | `ship_to.json` (sheet Ship-to Location Master) |
| GET | `/products` | `products.json` (sheet Product) |
| GET | `/activity-units` | `activity_units.json` (sheet Activity Unit LS Branch Map) |
| GET | `/agents` | `agents.json` (sheet Agent Master) |
| GET | `/ls` | `ls.json` (sheet LS List) |
| GET | `/health` | — |

The Japan team has not shared their API yet, so this mock does not invent any filter or matching rule. Each endpoint returns the sheet as it is, paged with `skip` and `limit` (default 1000, max 5000). Field names are the sheet's English headers in snake_case. All matching is done by DMM on its side, so only the URL and DMM's `fieldMap` change when the real API arrives.

`GET /customers` also takes `company_name` and `ship_to_name`, to try out picking a customer from past orders (sheet Order Reg History Master, served as `/order-history`). With either filter it returns, in this order: customers of that company that past orders shipped to that ship-to, else every customer of that company, else every customer. Names are compared after NFKC normalization and without 株式会社 / 有限会社 / (株) / (有) and spaces. This is a sample, not a rule from the Japan team.

`GET /products` takes `product_name` and `GET /vessels` takes `vessel_name` (both also take `top`, default 20). They return the rows whose names look most like it, best first, so DMM can let the AI pick (for products, using the pack size too). Names are compared as character pairs after NFKC normalization, with hiragana turned into katakana, small kana into full size, and spaces and voicing marks removed. This is a sample, not a rule from the Japan team.

## Order registration

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/orders` | Register one order: header fields and its `lines` in one call |
| GET | `/orders` | List registered orders |
| GET | `/orders/{entry_no}` | One registered order, with the names filled from the masters |

ENCORE enters an order in two screens (sheets `Step1_Order_Reg` and `Step2_Order_Detail_Reg`). The mock takes both in one request. Field names follow the Field ID row of those sheets. Only the fields a user or Micro Steps enters are accepted; names that ENCORE fills from the masters (customer name, vessel name, address…) are added on save and returned by `GET /orders/{entry_no}`.

Required: `activity_code`, `customer_code`, `vessel_code`, `destination_code`, and at least one line with `item_code` and `quantity`. `final_delivery_date` (YYMMDD) is optional. Unknown fields are rejected, and every code is checked against the masters. Success is a `2xx` status; every error is a non-`2xx` status with `{"message": "..."}` listing all problems in one text, e.g. `422 {"message": "customer_code 'XXXX' not found; lines[0].item_code 'NOPE' not found"}`. The vessel code is compared without leading zeros, because the Vessel sheet stores `015425` as `15425`.

The response carries the `entry_no` and a `detail_no` / `order_no` per line. Orders are kept in MongoDB (`MONGODB_URI`, database `MONGODB_DB`, default `encore`); drop the `orders` and `counters` collections to start over.

```bash
curl -X POST -H "X-API-Key: changeme" -H "Content-Type: application/json" http://localhost:7102/orders \
  -d '{"activity_code":"18M8","customer_code":"BMGUB0","vessel_code":"015425","destination_code":"HD929","final_delivery_date":"261015","lines":[{"item_code":"SDA361","capacity":"15K","quantity":4}]}'
```

## Refresh the data

```bash
pip install openpyxl
python scripts/import_excel.py "<path>/MicroSteps_FAX_to_ENCORE_Field_Mapping.xlsx"
```

## Run locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 7102
```

## Run with Docker

```bash
docker compose up --build
```

## Example

```bash
curl -H "X-API-Key: changeme" "http://localhost:7102/vessels"

curl -H "X-API-Key: changeme" "http://localhost:7102/customers?skip=1000&limit=1000"
```
