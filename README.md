# 🧩 Microsoft Fabric — End-to-End Analytics

[![Deploy](https://github.com/sourabhxmishra/fabric-analytics-e2e/actions/workflows/deploy.yml/badge.svg)](https://github.com/sourabhxmishra/fabric-analytics-e2e/actions/workflows/deploy.yml)
[![Microsoft Fabric](https://img.shields.io/badge/Microsoft-Fabric-107C10)](https://learn.microsoft.com/fabric/)
[![OneLake](https://img.shields.io/badge/OneLake-Medallion-2563eb)](notebooks/build_medallion.ipynb)
[![Semantic Model](https://img.shields.io/badge/Semantic%20Model-Direct%20Lake-blue)](docs/CASE-STUDY.md)
[![IaC](https://img.shields.io/badge/IaC-Bicep%20%2B%20Git%20integration-5C2D91)](capacity/capacity.bicep)

> **A OneLake medallion feeding a Direct Lake semantic model — Import-like speed on live data, no refresh window.**
>
> Synthetic sources → **bronze / silver / gold** Delta tables in **OneLake** → a **Direct Lake** semantic model → a Power BI report + a **Data Activator** low-stock alert. The Fabric capacity is provisioned with **Bicep**; every Fabric *item* is version-controlled through **Fabric Git integration**.

Built live on a **Fabric trial capacity** ($0). Part of my [data-engineering portfolio](https://github.com/sourabhxmishra) — see the companion **[case study →](docs/CASE-STUDY.md)** and **[walkthrough →](docs/WALKTHROUGH.md)**.

---

## 🏛️ Architecture

```mermaid
flowchart LR
    subgraph SRC["🔌 Sources"]
        A1["products.csv<br/><i>dimension</i>"]
        A2["sales.csv<br/><i>fact</i>"]
    end

    subgraph OL["🌊 OneLake — Medallion (Delta)"]
        direction TB
        B["🥉 <b>bronze</b><br/>raw, as-ingested"]
        S["🥈 <b>silver</b><br/>typed · deduped · to_date"]
        G["🥇 <b>gold</b><br/>sales_by_category<br/>product_stock (+ low_stock)"]
        B --> S --> G
    end

    SM["🧠 <b>Semantic Model</b><br/>Direct Lake"]
    RPT["📊 <b>Power BI Report</b><br/>sales by category · low stock"]
    ACT["🔔 <b>Data Activator</b><br/>alert when low_stock = true"]

    A1 --> B
    A2 --> B
    G --> SM --> RPT
    G --> ACT

    classDef lake fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef serve fill:#dcfce7,stroke:#16a34a,color:#14532d;
    classDef alert fill:#fef9c3,stroke:#ca8a04,color:#713f12;
    class B,S,G lake;
    class SM,RPT serve;
    class ACT alert;
```

The **gold** layer is deliberately clean and column-typed so the semantic model stays on the fast **Direct Lake** path (no DirectQuery fallback). See the [case study](docs/CASE-STUDY.md) for the Direct Lake vs Import tradeoffs.

---

## 🎯 What this demonstrates

| Skill | Where |
|-------|-------|
| **Lakehouse / medallion architecture** | [`notebooks/build_medallion.ipynb`](notebooks/build_medallion.ipynb) — bronze → silver → gold Delta tables in OneLake |
| **PySpark transformations** | typing, `to_date`, dedupe, joins, aggregations, a derived `low_stock` flag |
| **Direct Lake semantic modelling** | gold Delta tables served with no import / no refresh — [case study](docs/CASE-STUDY.md) |
| **Data Activator (Reflex)** | threshold alert watching `gold.product_stock.low_stock` |
| **Infrastructure as Code, the Fabric way** | [`capacity/capacity.bicep`](capacity/capacity.bicep) for the capacity + **Git integration** for item definitions |
| **CI / deployment pipelines** | [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) promotes items test → prod via the Fabric REST API |
| **Reproducibility** | deterministic synthetic data ([`data/generate.py`](data/generate.py)); the notebook regenerates it inline — no manual upload |

---

## 📁 Repository structure

```text
fabric-analytics-e2e/
├── capacity/
│   └── capacity.bicep            # the ONLY ARM/Bicep — provisions the Fabric (F-SKU) capacity
├── notebooks/
│   └── build_medallion.ipynb     # PySpark: bronze → silver → gold in OneLake
├── data/
│   ├── generate.py               # deterministic synthetic products.csv + sales.csv
│   ├── build_nb.py               # regenerates the notebook from source (json)
│   ├── products.csv              # product dimension (with reorder levels)
│   └── sales.csv                 # sales fact (order lines)
├── workspace/                    # Fabric item definitions, synced via Git integration
├── .github/workflows/
│   └── deploy.yml                # trigger the Fabric deployment pipeline (REST)
└── docs/
    ├── WALKTHROUGH.md            # reproduce it end-to-end
    ├── CASE-STUDY.md             # Direct Lake vs Import — design & tradeoffs
    └── img/                      # proof-it-ran screenshots
```

> 💡 **In Fabric, "IaC" is Git integration + deployment pipelines — not Bicep per item.** Bicep provisions only the *capacity*; the lakehouse, semantic model, report and Reflex live as code under `workspace/` and are promoted through the deployment pipeline.

---

## 🥉🥈🥇 The medallion, in one notebook

[`notebooks/build_medallion.ipynb`](notebooks/build_medallion.ipynb) is self-contained — it generates the data inline (so there's no upload step) and writes Delta tables into the attached lakehouse:

| Layer | Table(s) | What happens |
|-------|----------|--------------|
| 🥉 **bronze** | `bronze.products`, `bronze.sales` | raw rows, exactly as generated |
| 🥈 **silver** | `silver.products`, `silver.sales` | typed, `order_date → date`, deduped on `order_id` |
| 🥇 **gold** | `gold.sales_by_category` | revenue + units per `order_date` × `category` |
| 🥇 **gold** | `gold.product_stock` | products enriched with `units_sold` and a `low_stock = stock_qty ≤ reorder_level` flag |

`gold.product_stock.low_stock` is what the **Data Activator** alert watches, and `gold.sales_by_category` drives the report's trend visuals.

---

## 🚀 Reproduce it

**Prerequisites:** a Fabric-enabled work account (a `*.onmicrosoft.com` UPN) with a **Fabric trial** or an F-SKU capacity.

```bash
# 1. (optional) provision a dedicated capacity — the trial capacity also works for free
az deployment group create -g <rg> \
  -f capacity/capacity.bicep \
  -p name=<lowercasename> adminUpn=<you>@<tenant>.onmicrosoft.com

# 2. regenerate the data / notebook locally if you want to tweak them
python data/generate.py
python data/build_nb.py
```

Then, in the Fabric portal (full steps in **[docs/WALKTHROUGH.md](docs/WALKTHROUGH.md)**):

1. Create a **workspace** on the trial/F-SKU capacity.
2. Create a **lakehouse** (schemas enabled) — `SalesLakehouse`.
3. **Import** `notebooks/build_medallion.ipynb`, attach the lakehouse as default, **Run all**.
4. Create a **Direct Lake semantic model** over the two `gold` tables.
5. Build a **report** (sales-by-category trend + low-stock table).
6. Add a **Data Activator** alert on `low_stock = true`.
7. Bind the workspace to this repo via **Workspace settings → Git integration** so item definitions land in `workspace/`.

---

## 🖼️ Live proof

The medallion + **Direct Lake** model, built live on a Fabric trial capacity and materialized into **OneLake**.

**🥇 Gold marts in OneLake** — `sales_by_category` (48 rows) and `product_stock` (15 products, **8 low-stock**), queried live:

![Gold marts materialized in OneLake](docs/img/gold-counts.png)

**🧠 Direct Lake semantic model** (`SalesModel`) over the two gold tables — Import-like speed on live data, no refresh window:

![Direct Lake semantic model over the gold tables](docs/img/semantic-model.png)

**📊 Power BI report** — auto-generated over the Direct Lake model: a revenue trend, revenue by category, and sales KPIs, all on live data:

![Power BI report over the Direct Lake model](docs/img/report.png)

**🔔 Data Activator** — an alert wired straight from the report into a **Power BI Activator** (Reflex) item, so a change in the monitored measure fires a Teams notification:

![Data Activator alert stored in a Power BI Activator item](docs/img/data-activator.png)

`sales_by_category` drives the report's trend visuals, and `product_stock.low_stock` (**8** flagged items) is modeled for the same alert pattern. The bronze → silver → gold logic lives in [`notebooks/build_medallion.ipynb`](notebooks/build_medallion.ipynb) (GitHub renders it inline); the annotated build is in **[docs/WALKTHROUGH.md](docs/WALKTHROUGH.md)**.

> **A note on the ingestion path (kept honest).** The medallion transforms are authored in PySpark in the notebook. While building this live, the trial capacity's **Spark pool was throttled** (`TooManyRequestsForCapacity`), so the gold marts were materialized into OneLake through a Fabric **Warehouse** using **non-Spark T-SQL** — `CREATE TABLE AS SELECT * FROM OPENROWSET(...)` over the generated Parquet — which lands the *same* Delta tables the Direct Lake model reads. The data, the model, and the numbers above are all real and live.

---

## 💸 Cost

Everything here runs on the **Fabric trial capacity ($0)**. The `capacity.bicep` defaults to **F2** (the smallest SKU) if you'd rather provision a dedicated capacity — pause or delete it when you're done. The repo, diagram and case study stay live forever.

---

## 📚 More

- **[Case study: Direct Lake vs Import](docs/CASE-STUDY.md)** — the design decisions and tradeoffs
- **[Walkthrough](docs/WALKTHROUGH.md)** — reproduce the whole thing
- **[Portfolio](https://github.com/sourabhxmishra)** — the rest of the data-engineering projects
