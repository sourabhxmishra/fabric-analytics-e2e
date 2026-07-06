"""Generate a small, deterministic synthetic dataset for the Fabric medallion demo.

    python data/generate.py

Writes two source files the Dataflow Gen2 / notebook ingest into OneLake bronze:
  - products.csv : the product dimension (with stock levels + reorder points)
  - sales.csv    : the sales fact (order lines)

Several products are intentionally at/under their reorder level so the gold layer surfaces
"low stock" rows for the Data Activator alert.
"""
from __future__ import annotations

import csv
import os
import random
from datetime import date, timedelta

random.seed(7)

HERE = os.path.dirname(os.path.abspath(__file__))

# product_id, name, category, unit_price, stock_qty, reorder_level
PRODUCTS = [
    ("P-001", "Wireless Mouse", "Accessories", 25.00, 120, 40),
    ("P-002", "Mechanical Keyboard", "Accessories", 80.00, 35, 40),
    ("P-003", "USB-C Hub", "Accessories", 45.00, 18, 25),
    ("P-004", '27" Monitor', "Displays", 220.00, 60, 20),
    ("P-005", '34" Ultrawide', "Displays", 480.00, 12, 15),
    ("P-006", "Laptop Stand", "Accessories", 35.00, 200, 50),
    ("P-007", "Noise-Cancel Headphones", "Audio", 180.00, 28, 30),
    ("P-008", "Webcam 1080p", "Audio", 60.00, 75, 30),
    ("P-009", "Desk Lamp", "Office", 40.00, 90, 25),
    ("P-010", "Ergo Chair", "Office", 320.00, 8, 10),
    ("P-011", "Standing Desk", "Office", 540.00, 15, 12),
    ("P-012", "SSD 1TB", "Storage", 110.00, 140, 40),
    ("P-013", "SSD 2TB", "Storage", 190.00, 22, 30),
    ("P-014", "Docking Station", "Accessories", 150.00, 19, 25),
    ("P-015", "4K Monitor", "Displays", 650.00, 9, 10),
]

REGIONS = ["North", "South", "East", "West"]


def write_products() -> None:
    with open(os.path.join(HERE, "products.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["product_id", "product_name", "category", "unit_price", "stock_qty", "reorder_level"])
        w.writerows(PRODUCTS)


def write_sales(n: int = 60) -> None:
    ids = [p[0] for p in PRODUCTS]
    start = date(2026, 6, 1)
    with open(os.path.join(HERE, "sales.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["order_id", "order_date", "product_id", "quantity", "region"])
        for i in range(1, n + 1):
            d = start + timedelta(days=random.randint(0, 29))
            w.writerow([
                f"S-{2001 + i}",
                d.isoformat(),
                random.choice(ids),
                random.randint(1, 6),
                random.choice(REGIONS),
            ])


if __name__ == "__main__":
    write_products()
    write_sales()
    print("wrote products.csv + sales.csv")
