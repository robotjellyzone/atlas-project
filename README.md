# Atlas — Agentic E-commerce Operations Intelligence (Olist)

[![CI](https://github.com/robotjellyzone/Personalized-Recommender-project/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/robotjellyzone/Personalized-Recommender-project/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Google Gemini ADK](https://img.shields.io/badge/Google%20Gemini-886FBF?logo=googlegemini&logoColor=fff)
![Hugging Face Sentence Transformers](https://img.shields.io/badge/Hugging%20Face-FFD21E?logo=huggingface&logoColor=000)
![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)
![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-000?logo=opentelemetry&logoColor=fff)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![Apache Airflow](https://img.shields.io/badge/Apache%20Airflow-017CEE?logo=apacheairflow&logoColor=fff)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=fff)
---

Atlas is an e-commerce operations intelligence project built on the Olist Brazilian E-Commerce Public Dataset. It helps investigate order volume, revenue, cancellations, delivery performance, seller and category patterns, and customer-review themes.

The project combines data preparation, deterministic analytics, statistical tests, anomaly detection, review retrieval, and a web dashboard. It can generate an evidence-based report without requiring an external API key.

## Why the name Atlas?

Atlas is named for its role as a guide to a large and complex e-commerce dataset. Just as Atlas represents a collection of maps, this project brings together orders, customers, payments, delivery information, sellers, products, and reviews into a structured view that helps users navigate and investigate operations.

## Problem

E-commerce operations teams often have order, delivery, payment, seller, and customer-review data spread across multiple tables. Investigating a problem can require manual joins, repeated calculations, and disconnected analysis, making it difficult to identify trends, compare segments, and understand customer impact.

## Solution

Atlas prepares the Olist data into analysis-ready tables and provides a structured workflow for investigating operational questions. It calculates key metrics, compares periods and segments, detects unusual patterns, and retrieves relevant customer-review evidence. Results are presented through a dashboard and API, allowing users to move from a broad question to supporting metrics and evidence without manually assembling the analysis.

## Demo:

![demo](Olist_project_demo.gif)

## Overview

- Analyze historical Olist orders and related customer, item, payment, product, seller, and review data.
- Compare operational metrics across time periods, states, categories, and sellers.
- Identify unusual activity with anomaly detection.
- Retrieve real customer reviews related to an investigation.
- Explore results through an interactive Streamlit dashboard.
- Expose analytics through FastAPI endpoints and API documentation.

## How it works

1. The Olist CSV files are downloaded and placed in `data/raw/olist/`.
2. The preparation pipeline cleans and joins the source tables, aggregates them to the correct grain, and creates processed files.
3. The API loads the prepared data and provides KPI, segment, statistical, anomaly, and review queries.
4. The dashboard sends investigation requests to the API and displays charts, metrics, comparisons, and supporting evidence.
5. Optional report-synthesis and external integrations can enrich the deterministic results.

# Architecture

```mermaid
flowchart TD
  U[Analyst / Streamlit] --> API[FastAPI]
  API --> ORCH[Atlas Olist Orchestrator]
  ORCH --> DATA[Olist Data Agent]
  ORCH --> STATS[Statistics Agent]
  ORCH --> ML[IsolationForest Operations Agent]
  ORCH --> RAG[Customer Review Retrieval Agent]
  DATA --> OF[(Order facts)]
  STATS --> OF
  ML --> OF
  RAG --> REV[(Real Olist review text)]
  OF --> VAL[Validation Gate]
  REV --> VAL
  VAL --> GEM[Gemini evidence-grounded report synthesis]
  GEM --> API
  ADK[Google ADK coordinator] --> MCP[Read-only Olist MCP tools]
  MCP --> OF
  MCP --> REV
  API --> TEL[OpenTelemetry + Prometheus]
  ADK --> TEL
  RAW[Original Kaggle Olist CSV tables] --> PREP[Grain-safe preparation]
  PREP --> OF
  PREP --> REV
```

## How to Run?

After completing the local setup below:

1. Start the API with `make api`.
2. Start the dashboard with `make ui`.
3. Open the Streamlit URL, usually `http://localhost:8501`.
4. Select or enter an operations question, such as delivery performance or cancellation trends.
5. Review the resulting metrics, period comparisons, charts, statistical findings, and supporting customer-review evidence.

The API documentation is available at `http://localhost:8000/docs`, and Prometheus metrics are available at `http://localhost:8000/metrics`.

## 1. Download the original Olist dataset

Download the dataset from [Kaggle — Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Extract the CSV files into:

```text
data/raw/olist/
```

The preparation step expects these eight files:

```text
olist_orders_dataset.csv
olist_customers_dataset.csv
olist_order_items_dataset.csv
olist_order_payments_dataset.csv
olist_order_reviews_dataset.csv
olist_products_dataset.csv
olist_sellers_dataset.csv
product_category_name_translation.csv
```

`olist_geolocation_dataset.csv` is optional for a future geospatial extension.

**Dataset/license note:** Kaggle identifies the dataset as CC BY-NC-SA 4.0. Attribute Olist and the source, preserve the license and share-alike terms for adaptations, and respect the non-commercial restriction. Review the license before using the dataset in a commercial product.

## 2. Install and prepare the data

Requires Python 3.11+.

```bash
git clone <your-repository-url>
cd atlas-project
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

python -m pip install -e ".[dev,agents,mcp,observability]"
cp .env.example .env        # Windows: copy .env.example .env
make prepare
make quality
```

`make prepare` creates the processed tables in `data/processed/olist/`:

- `orders_enriched.csv`: exactly one row per order.
- `order_items_enriched.csv`: one row per line item with product category and seller attributes.
- `review_documents.csv`: real customer review text with order metadata for retrieval.
- `data_quality.json`: row counts, date coverage and key-integrity checks.


## 3. Run Atlas locally

Terminal 1 — API:

```bash
make api
```

Terminal 2 — dashboard:

```bash
make ui
```

Open the Streamlit URL (usually `http://localhost:8501`). API docs are at `http://localhost:8000/docs`; Prometheus metrics are at `http://localhost:8000/metrics`.

The comparison windows are anchored to the **latest purchase date present in the historical Olist data**, not today's date. The dataset is historical (2016–2018), so Atlas is an offline analytics/investigation platform, not live monitoring of Olist today.

## 4. Enable Gemini + Google ADK + MCP

1. Create an API key at [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Set `GEMINI_API_KEY` and `GOOGLE_API_KEY` in `.env`.
3. In a terminal, start MCP: `make mcp` (port 8001).
4. In another terminal, start ADK: `make adk` (port 8002).
5. Select the `atlas_adk` agent and ask: `Investigate late delivery performance. Compare states and product categories, test the period difference, and retrieve customer review evidence.`

## MCP SDK compatibility

The project targets MCP Python SDK v2, using `mcp.server.mcpserver.MCPServer` and Streamable HTTP. The ADK MCP client connects to the `/mcp` endpoint.

MCP tools:

- `get_olist_kpi_snapshot`
- `compare_olist_segments`
- `test_olist_operational_changes`
- `search_olist_customer_reviews`

The main FastAPI path uses deterministic Python specialists and Gemini for optional report synthesis. The ADK UI is a separate LLM-driven agent-team runtime connected to the same read-only MCP tools.

## 5. Optional multilingual vector RAG

The default TF-IDF index works locally without another service. Olist review comments are largely Portuguese, so for English-language semantic retrieval install the multilingual embedding backend:

```bash
python -m pip install -e ".[rag]"
```

Set `ATLAS_RAG_BACKEND=qdrant` in `.env`, then run the investigation. This uses `paraphrase-multilingual-MiniLM-L12-v2` and local embedded Qdrant. The model is downloaded on first use.

## 6. Optional DuckDB warehouse

```bash
make warehouse
```

This materializes the prepared order, item and review tables in `data/atlas_olist.duckdb` and creates a daily operations view.

## 7. Tests and evaluation

```bash
make test
make eval
```

The tests use tiny temporary CSV fixtures to test transformation and code behaviour; they are not bundled application data. `make eval` runs data/system readiness checks over your downloaded Olist dataset.

## Supported business questions

- Did the late-delivery rate change in the latest historical period?
- Which Brazilian customer states have the highest delivery delay or cancellation rates?
- Which product categories or sellers are associated with lower review scores?
- How did order volume, item GMV, freight value or AOV change?
- What do actual customer reviews say about delivery, product quality or customer service?
- Are there unusual daily order, GMV, cancellation, delivery or review-score patterns?


## Project structure

```text
atlas-project/
├── atlas_adk/                 # Google ADK root agent and specialist subagents
├── dashboard/                 # Streamlit interface
├── src/atlas/
│   ├── agents/                # Data, statistics, ML and review retrieval agents
│   ├── analytics/             # Olist KPI and segment calculations
│   ├── api/                   # FastAPI endpoints and Pydantic schemas
│   ├── data/                  # Olist preparation, loading and DuckDB
│   ├── evaluation/             # Olist data/system checks
│   ├── llm/                   # Gemini synthesis + deterministic fallback
│   ├── mcp/                   # Read-only MCP server tools
│   ├── observability/          # OpenTelemetry and Prometheus instrumentation
│   └── orchestration/          # Parallel specialist execution and validation
├── scripts/                   # Prepare, validate, snapshot, warehouse, evaluate
├── airflow/dags/              # Manual Olist refresh/quality pipeline
├── tests/                     # Isolated unit/integration test fixtures
└── monitoring/prometheus/     # Prometheus scrape configuration
```

## Agents Working Together
---
### Agent roles

| Agent | Input | Output | Execution |
|---|---|---|---|
| Orchestrator | question, order window | fan-out, collection, validation, evidence aggregation | deterministic Python coordinator; separate Gemini ADK root-agent path |
| Olist Data Analyst | one-row-per-order fact table | orders, item GMV, AOV, cancellation, delivery and segment comparisons | deterministic Python |
| Statistics Analyst | order-level time windows | late-delivery/cancellation proportion tests, review/delivery-time tests | deterministic Python / SciPy |
| Operations ML Investigator | daily order-level metrics | unusual dates from historical IsolationForest model | scikit-learn |
| Customer Voice / Knowledge Analyst | question + review document corpus | ranked real review excerpts with review IDs and metadata | TF-IDF or optional multilingual SentenceTransformers + Qdrant |
| Validation Agent | specialist outputs and period metadata | pass/fail checks, warnings and causal limitation | deterministic Python |
| Reporting Agent | structured evidence JSON | Markdown narrative | Gemini if configured, otherwise deterministic local report |