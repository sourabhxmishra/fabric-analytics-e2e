"""Build build_medallion.ipynb — the Fabric notebook that builds the OneLake medallion.

    python data/build_nb.py

Writes a self-contained notebook (generates the data inline, so no upload step) that creates
bronze/silver/gold schemas in the attached lakehouse and writes Delta tables the Direct Lake
semantic model reads. `spark` / `display` are provided by the Fabric runtime.
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "notebooks", "build_medallion.ipynb")

CELLS = [
    ("markdown", """# Build the sales medallion (bronze -> silver -> gold)
Self-contained: generates the product + sales data inline, then writes Delta tables into the
attached lakehouse across **bronze / silver / gold** schemas. The gold tables feed the Direct Lake
semantic model and the Data Activator low-stock alert."""),
    ("code", '''from datetime import date, timedelta
import random

from pyspark.sql import functions as F
from pyspark.sql import types as T

random.seed(7)

products = [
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
prod_schema = T.StructType([
    T.StructField("product_id", T.StringType()),
    T.StructField("product_name", T.StringType()),
    T.StructField("category", T.StringType()),
    T.StructField("unit_price", T.DoubleType()),
    T.StructField("stock_qty", T.IntegerType()),
    T.StructField("reorder_level", T.IntegerType()),
])

regions = ["North", "South", "East", "West"]
ids = [p[0] for p in products]
start = date(2026, 6, 1)
sales = []
for i in range(1, 61):
    d = start + timedelta(days=random.randint(0, 29))
    sales.append((f"S-{2001 + i}", d.isoformat(), random.choice(ids), random.randint(1, 6), random.choice(regions)))
sales_schema = T.StructType([
    T.StructField("order_id", T.StringType()),
    T.StructField("order_date", T.StringType()),
    T.StructField("product_id", T.StringType()),
    T.StructField("quantity", T.IntegerType()),
    T.StructField("region", T.StringType()),
])

products_df = spark.createDataFrame(products, prod_schema)
sales_df = spark.createDataFrame(sales, sales_schema)
print("generated products:", products_df.count(), " sales:", sales_df.count())'''),
    ("code", '''# Bronze — raw, as-generated
for s in ["bronze", "silver", "gold"]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {s}")

products_df.write.mode("overwrite").format("delta").saveAsTable("bronze.products")
sales_df.write.mode("overwrite").format("delta").saveAsTable("bronze.sales")
print("bronze.products + bronze.sales written")'''),
    ("code", '''# Silver — typed + deduped
silver_products = spark.table("bronze.products")
silver_sales = (
    spark.table("bronze.sales")
    .withColumn("order_date", F.to_date("order_date"))
    .dropDuplicates(["order_id"])
)
silver_products.write.mode("overwrite").format("delta").saveAsTable("silver.products")
silver_sales.write.mode("overwrite").format("delta").saveAsTable("silver.sales")
print("silver.products + silver.sales written")'''),
    ("code", '''# Gold — business marts
s = spark.table("silver.sales")
p = spark.table("silver.products")

enriched = s.join(p, "product_id").withColumn("revenue", F.col("quantity") * F.col("unit_price"))
gold_sales_by_category = (
    enriched.groupBy("order_date", "category")
    .agg(F.round(F.sum("revenue"), 2).alias("revenue"), F.sum("quantity").alias("units"))
    .orderBy("order_date", "category")
)

sold = s.groupBy("product_id").agg(F.sum("quantity").alias("units_sold"))
gold_product_stock = (
    p.join(sold, "product_id", "left")
    .fillna({"units_sold": 0})
    .withColumn("low_stock", F.col("stock_qty") <= F.col("reorder_level"))
    .select("product_id", "product_name", "category", "unit_price",
            "stock_qty", "reorder_level", "units_sold", "low_stock")
)

gold_sales_by_category.write.mode("overwrite").format("delta").saveAsTable("gold.sales_by_category")
gold_product_stock.write.mode("overwrite").format("delta").saveAsTable("gold.product_stock")
print("gold.sales_by_category + gold.product_stock written")'''),
    ("code", '''# Verify — low-stock products drive the Data Activator alert
print("Low-stock products:")
spark.table("gold.product_stock").where("low_stock = true") \\
    .select("product_id", "product_name", "stock_qty", "reorder_level").show(truncate=False)
display(spark.table("gold.product_stock").orderBy("low_stock", ascending=False))'''),
]


def cell(kind: str, src: str) -> dict:
    lines = src.splitlines(keepends=True)
    base = {"cell_type": kind, "metadata": {}, "source": lines}
    if kind == "code":
        base["execution_count"] = None
        base["outputs"] = []
    return base


def main() -> None:
    nb = {
        "cells": [cell(k, s) for k, s in CELLS],
        "metadata": {
            "language_info": {"name": "python"},
            "kernelspec": {"name": "synapse_pyspark", "display_name": "Synapse PySpark"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(nb, f, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
