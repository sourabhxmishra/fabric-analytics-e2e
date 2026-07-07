"""Spark-free builder for the gold marts — materialize the tables without a Spark session.

    python data/build_gold.py

Reads data/products.csv + data/sales.csv and writes the two gold marts to data/_gold/ as
Parquet (typed) and CSV, ready to load into the Fabric lakehouse via **Files -> Load to tables**.

This mirrors the silver/gold logic in notebooks/build_medallion.ipynb exactly, so the tables are
identical to what the PySpark notebook produces. It exists because the Fabric *trial* capacity's
Spark pool was unavailable — this lets Direct Lake read real gold tables without the Spark pool.
"""
from __future__ import annotations

import csv
import os
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_gold")


def _read(name: str) -> list[dict]:
    with open(os.path.join(HERE, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build() -> tuple[list[dict], list[dict]]:
    products = _read("products.csv")
    sales = _read("sales.csv")

    # silver.sales — dedupe on order_id (order_date is already an ISO date string)
    seen: set[str] = set()
    silver_sales = []
    for r in sales:
        if r["order_id"] in seen:
            continue
        seen.add(r["order_id"])
        silver_sales.append(r)

    prod_by_id = {p["product_id"]: p for p in products}

    # gold.sales_by_category — revenue + units per order_date x category
    agg: dict[tuple[str, str], list] = defaultdict(lambda: [Decimal("0"), 0])
    for s in silver_sales:
        p = prod_by_id[s["product_id"]]
        qty = int(s["quantity"])
        agg_key = (s["order_date"], p["category"])
        agg[agg_key][0] += Decimal(p["unit_price"]) * qty
        agg[agg_key][1] += qty
    sales_by_category = []
    for order_date, category in sorted(agg):
        revenue, units = agg[(order_date, category)]
        sales_by_category.append({
            "order_date": order_date,
            "category": category,
            "revenue": float(revenue.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "units": units,
        })

    # gold.product_stock — products enriched with units_sold + a low_stock flag
    sold: dict[str, int] = defaultdict(int)
    for s in silver_sales:
        sold[s["product_id"]] += int(s["quantity"])
    product_stock = []
    for p in products:
        product_stock.append({
            "product_id": p["product_id"],
            "product_name": p["product_name"],
            "category": p["category"],
            "unit_price": float(p["unit_price"]),
            "stock_qty": int(p["stock_qty"]),
            "reorder_level": int(p["reorder_level"]),
            "units_sold": sold.get(p["product_id"], 0),
            "low_stock": int(p["stock_qty"]) <= int(p["reorder_level"]),
        })
    return sales_by_category, product_stock


def _write_csv(rows: list[dict], path: str, fields: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            row = dict(r)
            if "low_stock" in row:
                row["low_stock"] = "true" if row["low_stock"] else "false"
            w.writerow(row)


def _write_parquet(sbc: list[dict], ps: list[dict]) -> bool:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except Exception as e:  # pyarrow not installed — CSV is enough
        print("parquet skipped (no pyarrow):", e)
        return False

    sbc_tbl = pa.table(
        {
            "order_date": [date.fromisoformat(r["order_date"]) for r in sbc],
            "category": [r["category"] for r in sbc],
            "revenue": [r["revenue"] for r in sbc],
            "units": [r["units"] for r in sbc],
        },
        schema=pa.schema([
            ("order_date", pa.date32()),
            ("category", pa.string()),
            ("revenue", pa.float64()),
            ("units", pa.int64()),
        ]),
    )
    ps_tbl = pa.table(
        {
            "product_id": [r["product_id"] for r in ps],
            "product_name": [r["product_name"] for r in ps],
            "category": [r["category"] for r in ps],
            "unit_price": [r["unit_price"] for r in ps],
            "stock_qty": [r["stock_qty"] for r in ps],
            "reorder_level": [r["reorder_level"] for r in ps],
            "units_sold": [r["units_sold"] for r in ps],
            "low_stock": [bool(r["low_stock"]) for r in ps],
        },
        schema=pa.schema([
            ("product_id", pa.string()),
            ("product_name", pa.string()),
            ("category", pa.string()),
            ("unit_price", pa.float64()),
            ("stock_qty", pa.int64()),
            ("reorder_level", pa.int64()),
            ("units_sold", pa.int64()),
            ("low_stock", pa.bool_()),
        ]),
    )
    pq.write_table(sbc_tbl, os.path.join(OUT, "sales_by_category.parquet"))
    pq.write_table(ps_tbl, os.path.join(OUT, "product_stock.parquet"))
    return True


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    sbc, ps = build()
    _write_csv(sbc, os.path.join(OUT, "sales_by_category.csv"),
               ["order_date", "category", "revenue", "units"])
    _write_csv(ps, os.path.join(OUT, "product_stock.csv"),
               ["product_id", "product_name", "category", "unit_price",
                "stock_qty", "reorder_level", "units_sold", "low_stock"])
    parquet = _write_parquet(sbc, ps)
    print(f"wrote gold -> {OUT}")
    print(f"  sales_by_category: {len(sbc)} rows")
    print(f"  product_stock:     {len(ps)} rows  (low_stock = {sum(r['low_stock'] for r in ps)})")
    print(f"  parquet={parquet}")


if __name__ == "__main__":
    main()
