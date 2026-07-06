# Walkthrough — build it end-to-end

This reproduces the whole solution on a **Fabric trial capacity** ($0). It assumes a Fabric-enabled work account (a `*.onmicrosoft.com` UPN).

> **Why so little Bicep?** In Fabric, "infrastructure as code" is **Git integration + deployment pipelines**. Bicep provisions only the *capacity* ([`capacity/capacity.bicep`](../capacity/capacity.bicep)); the lakehouse, notebook, semantic model, report and Reflex are **items** that live as code under `workspace/` once Git integration is bound.

---

## 0. Generate the data & notebook (local)

Deterministic, so anyone gets the same rows:

```bash
python data/generate.py     # → data/products.csv, data/sales.csv
python data/build_nb.py      # → notebooks/build_medallion.ipynb
```

The notebook is **self-contained** — it regenerates the same 15 products + 60 sales rows inline, so there's no upload step inside Fabric. Several products (e.g. `P-002`, `P-003`, `P-010`, `P-015`) sit **at or below** their reorder level on purpose, so the gold layer surfaces low-stock rows for the alert.

---

## 1. Create the workspace

Fabric portal → **Workspaces → New workspace** → name it (e.g. *Fabric Analytics E2E*) → under **Advanced**, assign it to the **Trial** (or an F-SKU) capacity.

> The workspace's **License mode** must be *Fabric Trial* or *Fabric capacity* — a Pro/PPU workspace can't host a lakehouse.

![The Fabric Analytics E2E workspace](img/workspace.png)

---

## 2. Create the lakehouse (schemas enabled)

**+ New item → Lakehouse** → name it `SalesLakehouse` → tick **Lakehouse schemas** (so `bronze` / `silver` / `gold` become real schemas).

Fabric auto-creates a **SQL analytics endpoint** and a default semantic model alongside it.

📸 `docs/img/lakehouse.png`

---

## 3. Import & run the medallion notebook

1. In the workspace: **Import → Notebook → From this computer** → pick [`notebooks/build_medallion.ipynb`](../notebooks/build_medallion.ipynb).
2. Open it and **attach `SalesLakehouse` as the default lakehouse** (Explorer → *Add data items* → your lakehouse → pin it).
3. **Run all.**

> ⚠️ **On a trial capacity, run the notebook once.** Spark sessions have a small concurrency ceiling; firing *Run all* repeatedly can trip `HTTP 430 TooManyRequestsForCapacity`. If you hit it, wait ~15–20 min for the earlier sessions to be reclaimed (they're not always shown as cancellable jobs in the Monitoring hub) and run once.

The cells write:

```text
bronze.products, bronze.sales
silver.products, silver.sales
gold.sales_by_category   ← revenue + units per date × category
gold.product_stock       ← + units_sold, + low_stock flag
```

The last cell prints the **low-stock products** and displays `gold.product_stock`.

📸 `docs/img/notebook-run.png` · `docs/img/lakehouse-gold.png`

---

## 4. Direct Lake semantic model

From the lakehouse → **New semantic model** → select `gold.sales_by_category` and `gold.product_stock` → create.

This model is **Direct Lake**: it reads the gold Delta tables directly from OneLake — no import, no refresh. Add a relationship on `category` if you want cross-filtering, and a couple of measures (e.g. `Total Revenue = SUM(sales_by_category[revenue])`).

> Keep gold **clean and column-typed** so the model stays on the fast Direct Lake path instead of falling back to DirectQuery — see the [case study](CASE-STUDY.md).

📸 `docs/img/semantic-model.png`

---

## 5. Report

From the semantic model → **New report**:

- a **line/column chart** of `revenue` by `order_date`, legend `category` (from `gold.sales_by_category`);
- a **table** of low-stock products filtered to `low_stock = true` (from `gold.product_stock`).

📸 `docs/img/report.png`

---

## 6. Data Activator (Reflex) low-stock alert

On the `gold.product_stock` table (or a report visual) → **Set alert** → condition `low_stock is true` → action *email / Teams*. This creates a **Reflex** item that watches the gold layer and fires when any product hits its reorder point.

📸 `docs/img/activator.png`

---

## 7. Git integration (items as code)

**Workspace settings → Git integration** → connect to this GitHub repo, folder `workspace/`. Fabric writes each item's definition (the semantic model as **TMDL**, the notebook, the report, the Reflex) into the repo, so everything is reviewable in pull requests and promotable through a **deployment pipeline** ([`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml)).

📸 `docs/img/git-integration.png`

---

## Teardown

Nothing to tear down on the **trial** capacity — it's free and expires on its own. If you provisioned a dedicated capacity via `capacity.bicep`, **pause or delete** it when you're done; the repo, diagram and case study stay live forever.
