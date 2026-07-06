# Direct Lake vs Import: designing a Fabric model that's fast *and* fresh

> **TL;DR** — I built an end-to-end Microsoft Fabric solution: a **OneLake medallion** (bronze → silver → gold, built in PySpark) feeds a **Direct Lake** semantic model that serves a Power BI report, and **Data Activator** fires a low-stock alert straight off the gold layer. The interesting engineering was all in the **Direct Lake vs Import** decision and keeping the model on the fast path.

---

## 🎯 The problem

Classic Power BI modelling forces a choice:

- **Import** — data is copied into an in-memory VertiPaq cache. Blazing fast to query, but **stale between refreshes** and increasingly painful (memory, refresh windows) as tables grow.
- **DirectQuery** — always live, but every visual round-trips to the source, so it's **slow** and puts load on the warehouse.

I wanted **both**: interactive, Import-like speed **and** live data, on a modern Fabric stack — without a refresh window to babysit.

---

## 🧭 The design

```mermaid
flowchart LR
    A["products.csv<br/>sales.csv"] --> B["🥉 bronze"]
    B --> S["🥈 silver<br/>typed · deduped"]
    S --> G["🥇 gold<br/>marts"]
    G --> SM["🧠 Direct Lake<br/>semantic model"]
    SM --> R["📊 report"]
    G --> ACT["🔔 Data Activator"]
```

- **Ingestion → OneLake medallion.** Raw rows land in **bronze**; **silver** types them (`order_date → date`), dedupes on `order_id`; **gold** builds the business marts. Every layer is a **Delta** table in OneLake, so there's one copy of the data that every engine (Spark, SQL, Power BI) reads.
- **Serving → Direct Lake.** The semantic model reads the **gold Delta tables directly from OneLake** — no import, no refresh. On first query it pages the needed columns into memory (VertiPaq), giving **Import-like speed on live data**. When the gold tables are rewritten, the model just… sees the new data.
- **Model as code (TMDL).** The semantic model is authored as **TMDL** and synced through **Fabric Git integration**, so measures and relationships are reviewable in a pull request like any other code.
- **Alerts → Data Activator.** A **Reflex** watches `gold.product_stock.low_stock` and pushes an alert when a product drops at or below its reorder level — the operational payoff of the whole pipeline.

---

## ⚖️ The tradeoffs

**1. Direct Lake can *fall back* to DirectQuery.** That's the catch that makes or breaks the pattern. Certain things — unsupported data types, views instead of tables, exceeding capacity guardrails — silently push the model onto the slow DirectQuery path. My mitigation was to keep **gold clean and column-typed**: plain Delta tables, simple types (`string`, `double`, `int`, `date`, `boolean`), no exotic constructs. The `low_stock` flag is a materialized `boolean` in gold rather than a model-side calculation, so filtering stays on the fast path.

**2. Where the work lives — notebook vs low-code.** Fabric offers Dataflows Gen2 (low-code Power Query) *and* notebooks. Low-code is great for straightforward ingestion, but I used a **PySpark notebook** for the medallion because the silver/gold logic (typing, dedupe, joins, the derived flag) is clearer and more testable as code — and it's self-contained (it generates its own data inline, so the demo has **no manual upload step**).

**3. Capacity sizing.** An **F2 / trial** capacity is fine for a demo, but Direct Lake's in-memory guardrails scale with the SKU. On a small capacity, very wide or very large gold tables are exactly what would trigger DirectQuery fallback — so "keep gold lean" is both a modelling *and* a capacity decision.

**4. Freshness vs framing.** Direct Lake is "always fresh," but the model only picks up new data when its **framing** updates (automatically after a write, or on a schedule). For this batch pipeline that's perfect; for sub-second streaming you'd reach for Real-Time Intelligence instead.

---

## 📈 The outcome

- **Interactive performance on live data** — the report queries the gold Delta tables with no import step and no refresh lag.
- **A version-controlled semantic model** — TMDL under Git integration, reviewable in PRs.
- **Operational alerting for free** — Data Activator reads the same gold table the report does, so the low-stock alert can never drift from what the business sees.
- **Reproducible & cheap** — deterministic synthetic data, one notebook, and a Fabric trial capacity ($0).

---

## 🔭 What I'd add next

- **Composite modelling** for a slowly-changing product dimension (Direct Lake gold + a small Import dimension).
- **Capacity Metrics** monitoring to watch for Direct Lake fallback and memory pressure as data grows.
- **Dataflows Gen2** as an alternative bronze-ingestion path to contrast low-code vs notebook maintainability.

---

*Repo (capacity Bicep + medallion notebook + Fabric items): [`github.com/sourabhxmishra/fabric-analytics-e2e`](https://github.com/sourabhxmishra/fabric-analytics-e2e)*
