# E-Commerce AI Agent Pipeline (Track A — Code-Based Agent)

An end-to-end **LangGraph** (`StateGraph`) AI agent pipeline that ingests `test_data.xlsx` from a single command and automatically produces marketplace-ready product content, SKU-named lifestyle images, competitor benchmarking, and a full sales analysis.

## Architecture (Track A — LangGraph)

The pipeline is implemented in Python using **LangGraph** with typed state (`PipelineState`), **Pydantic v2** structured outputs, exponential-backoff retry handling (`retry_with_backoff`), and a single CLI entry point (`main.py`):

```
START
  └─▶ ingest_and_clean      (Reads both Excel sheets directly; cleans ragged bullets & sales anomalies)
        └─▶ sales_analysis        (Computes KPIs, top/low/non-moving SKUs, channel/carrier splits, 5 insights)
              └─▶ content_generation    (Generates title, description, 5 features & attributes for all 25 SKUs)
                    └─▶ lifestyle_images      (Downloads Image URL 1 & generates 25 lifestyle images in output/images/)
                          └─▶ competitor_analysis   (Benchmarks 6 representative SKUs against market competitors)
                                └─▶ final_output          (Writes JSON, CSV, and Markdown reports to output/)
                                      └─▶ END
```

### Project Structure
- `main.py` — Single-command CLI entry point (`python main.py --input test_data.xlsx`)
- `src/graph.py` — LangGraph `StateGraph` wiring all 6 nodes
- `src/models.py` — Pydantic schemas & `PipelineState`
- `src/utils.py` — Retry/backoff decorator, logging, and LLM provider factory (`OpenAI` / `Ollama` / deterministic fallback)
- `src/nodes/ingest.py` — Direct Excel ingestion & automated data cleaning
- `src/nodes/sales.py` — Sales aggregation, low/non-moving SKU detection, & business insights
- `src/nodes/content.py` — LLM structured content generation with anti-hallucination validation & grounded fallback
- `src/nodes/images.py` — Image download, studio background removal, & lifestyle room compositing (supports `openai` `gpt-image-1` or `local` PIL compositor)
- `src/nodes/competitors.py` — Empirical `Our Price` derivation from `sales data` + competitor benchmarking
- `src/nodes/report.py` — Persists all structured outputs into `output/`

---

## How Data Cleaning & Edge Cases Were Handled

### 1. Vendor Data (`25` SKUs, `96` columns)
- **Ragged `Bullet 1` – `Bullet 20` columns:** Collapsed empty/NaN cells per SKU (average `13.6` non-empty bullets/SKU), stripped whitespace, and separated dimension bullets (`"in inches"`), collection promos (`"Check out our ... collection"`), style tags, and weight-capacity notes into structured attributes.
- **Trailing punctuation in `Material Used`:** Stripped trailing commas/whitespace (e.g., `"MDF, Faux Marble, PU Foil, "`).
- **Multi-carton shipping dimensions:** Counted active shipping cartons (`Ship Weight1..8 > 0`) and summed `total_ship_weight_lbs` per SKU.

### 2. Sales Data (`10,692` raw order lines, Jul–Sep 2025)
- **Cancelled orders (`452` lines):** Excluded from recognized sales revenue and units sold. Note that all `94` lines with `quantity <= 0` fall within `Cancelled` orders.
- **Pending orders (`22` lines):** Excluded from recognized sales revenue since they are not yet fulfilled.
- **`OJ Shipping` orders (`447` lines):** Included alongside `Processed` (`9,771` lines) as active in-transit fulfilled orders.
- **Zero-price / zero-amount active lines (`36` lines):** Excluded from revenue totals (likely warranty replacements or free samples) so they do not distort unit pricing or AOV.
- **Unmapped carriers (`1,593` `Carrier Not Mapped` lines):** Normalized to `"Unmapped"` and **retained** in sales totals so valid `Processed` revenue is not lost, while surfacing the carrier-mapping gap as a business insight.
- **Whitespace normalization:** Stripped leading/trailing spaces on `Customer Name` (e.g., `" weaver"`, `"Stonebridge Living  "`) and SKU identifiers.
- **Non-moving SKUs (`154` SKUs):** Identified SKUs present in the raw sales sheet that recorded `0` net units sold (appearing only in excluded Cancelled/Pending/`$0` lines).

### 3. Deriving "Our Price" for Competitor Benchmarking
- Because the `vendor data` sheet has no price column and its 25 `BM*` SKUs do not appear in `sales data`, `Our Price` is derived empirically from the `10,182` valid lines in `sales data` by matching each SKU's shipping weight/carton profile to the corresponding freight tier (`FEDX`/`UPSN` parcel-furniture tier vs. `LTL` heavy-furniture tier) and taking the empirical tier unit-price percentile.

---

## How to Run

### Prerequisites
```bash
pip install -r requirements.txt
```

### Run End-to-End Pipeline
```bash
python main.py --input test_data.xlsx
```

Optional flags:
- `--llm-provider auto|openai|ollama|none` (default: `auto` — uses `OPENAI_API_KEY` if set, otherwise local `Ollama`, with deterministic grounded fallback)
- `--image-backend auto|local|openai` (default: `auto` — uses `gpt-image-1` if `OPENAI_API_KEY` is set, otherwise local PIL studio-cutout + room compositor)
- `--image-limit N` (optional subset limit for image generation cost control)
- `--skip-web-search` (use offline market benchmarks instead of live DuckDuckGo search)

---

## Outputs Produced (`output/`)
- `output/product_content.json` & `output/product_content.csv` — Marketplace-ready titles, descriptions, 5 key features, and structured attributes for all 25 SKUs
- `output/images/{SKU}.png` — 25 SKU-named lifestyle images
- `output/competitor_analysis.json` & `output/competitor_analysis.csv` — Competitor benchmarking table for 6 representative SKUs
- `output/sales_analysis.json` & `output/sales_analysis.md` — Sales KPIs, top/low/non-moving SKUs, channel/carrier splits, and 5 business insights
- `output/final_report.md` — Consolidated executive report
