"""Node 6: Persist all structured outputs and executive markdown report."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict

from src.models import PipelineState
from src.utils import get_logger


def final_output_node(state: PipelineState) -> Dict[str, Any]:
    """Write JSON, CSV, and Markdown deliverables into the output directory."""
    logger = get_logger("final_output")
    out_dir = Path(state["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    listings = state["product_listings"]
    sales = state["sales_analysis"]
    cleaning = state["cleaning_report"]
    competitors = state["competitor_benchmarks"]
    images = state["image_results"]

    # 1. Product Content (JSON + CSV)
    content_json_path = out_dir / "product_content.json"
    content_json_path.write_text(
        json.dumps([item.model_dump() for item in listings], indent=2),
        encoding="utf-8",
    )

    content_csv_path = out_dir / "product_content.csv"
    with content_csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "SKU",
            "Product Title",
            "Product Description",
            "Feature 1",
            "Feature 2",
            "Feature 3",
            "Feature 4",
            "Feature 5",
            "Brand",
            "Color",
            "Material",
            "Assembly Required",
            "Dimensions",
            "Weight",
            "Weight Capacity",
            "Style",
            "Collection",
            "Shipping Cartons",
            "Shipping Weight (lbs)",
            "Generation Method",
        ])
        for item in listings:
            a = item.important_attributes
            writer.writerow([
                item.sku,
                item.product_title,
                item.product_description,
                *item.key_features,
                a.brand,
                a.color,
                a.material,
                a.assembly_required,
                a.dimensions,
                a.weight or "",
                a.weight_capacity or "",
                a.style or "",
                a.collection or "",
                a.shipping_cartons,
                a.shipping_weight_lbs or "",
                item.generation_method,
            ])

    # 2. Competitor Analysis (JSON + CSV)
    comp_json_path = out_dir / "competitor_analysis.json"
    comp_json_path.write_text(
        json.dumps([c.model_dump() for c in competitors], indent=2),
        encoding="utf-8",
    )

    comp_csv_path = out_dir / "competitor_analysis.csv"
    with comp_csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "SKU",
            "Our Product",
            "Competitor Product",
            "Marketplace/Website",
            "Competitor Price",
            "Our Price",
            "Price Difference",
            "Price Diff %",
            "Our Price Source",
            "Competitive Insight",
        ])
        for c in competitors:
            writer.writerow([
                c.sku,
                c.our_product_title,
                c.competitor_product,
                c.marketplace_or_website,
                f"{c.competitor_price:.2f}",
                f"{c.our_price:.2f}",
                f"{c.price_difference:+.2f}",
                f"{c.price_difference_pct:+.1f}%",
                c.our_price_source,
                c.competitive_insight,
            ])

    # 3. Sales Analysis (JSON + Markdown)
    sales_json_path = out_dir / "sales_analysis.json"
    sales_json_path.write_text(
        json.dumps(
            {
                "cleaning_report": cleaning.model_dump(),
                "sales_analysis": sales.model_dump(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 4. Executive Final Report (Markdown)
    ok_imgs = sum(1 for r in images if r.status == "success")
    lines = [
        "# E-Commerce Automation Pipeline — Final Report",
        "",
        "## 1. Data Ingestion & Cleaning Summary",
        f"- **Vendor SKUs processed:** {cleaning.vendor_rows_cleaned} (avg {cleaning.avg_non_empty_bullets:.1f} non-empty bullets/SKU)",
        f"- **Raw sales lines:** {cleaning.sales_rows_raw:,}",
        f"- **Valid recognized sales lines:** {cleaning.sales_rows_valid:,} (`Processed` + {cleaning.oj_shipping_rows_included:,} `OJ Shipping` in-transit)",
        f"- **Excluded lines:** {cleaning.cancelled_rows_excluded:,} `Cancelled`, {cleaning.pending_rows_excluded:,} `Pending`, {cleaning.zero_price_rows_excluded:,} zero-price/replacement lines",
        f"- **Carrier normalization:** {cleaning.unmapped_carrier_rows_normalized:,} `Carrier Not Mapped` lines normalized to `Unmapped` (retained in revenue)",
        "",
        "### Cleaning Notes",
        *[f"- {n}" for n in cleaning.notes],
        "",
        "## 2. Sales Analysis (Jul–Sep 2025)",
        f"- **Date Range:** {sales.date_range_start} to {sales.date_range_end}",
        f"- **Total Sales:** \${sales.total_sales:,.2f}",
        f"- **Units Sold:** {sales.units_sold:,}",
        f"- **Valid Orders:** {sales.total_valid_orders:,} (AOV: \${sales.average_order_value:,.2f})",
        "",
        "### Top 10 Performing SKUs (by Revenue)",
        "| Masked SKU | Revenue | Units | Orders | Avg Price | Supplier |",
        "|---|---:|---:|---:|---:|---|",
        *[
            f"| {s.masked_sku} | \${s.total_revenue:,.2f} | {s.units_sold:,} | {s.order_count:,} | \${s.avg_unit_price:,.2f} | {s.vendor_type} |"
            for s in sales.top_performing_skus_by_revenue
        ],
        "",
        "### Low-Moving SKUs (Sample of 1-Unit SKUs)",
        "| Masked SKU | Revenue | Units | Avg Price | Supplier |",
        "|---|---:|---:|---:|---|",
        *[
            f"| {s.masked_sku} | \${s.total_revenue:,.2f} | {s.units_sold} | \${s.avg_unit_price:,.2f} | {s.vendor_type} |"
            for s in sales.low_moving_skus[:10]
        ],
        "",
        "### Non-Moving SKUs (0 Net Units Sold — Only Cancelled/Pending/\$0 Lines)",
        "| Masked SKU | Excluded Order Count | Avg Quoted Price | Supplier |",
        "|---|---:|---:|---|",
        *[
            f"| {s.masked_sku} | {s.order_count} | \${s.avg_unit_price:,.2f} | {s.vendor_type} |"
            for s in sales.non_moving_skus[:10]
        ],
        "",
        "### Business Insights",
        *[f"{idx}. {ins}" for idx, ins in enumerate(sales.business_insights, 1)],
        "",
        "## 3. Product Content Generation",
        f"- Generated marketplace-ready titles, descriptions, 5 key features, and structured attributes for **{len(listings)} / 25 SKUs**.",
        f"- Saved to `output/product_content.json` and `output/product_content.csv`.",
        "",
        "## 4. Lifestyle Image Generation",
        f"- Generated **{ok_imgs} / {len(images)}** SKU-named lifestyle images in `output/images/{{SKU}}.png`.",
        "",
        "## 5. Competitor Benchmarking",
        "| SKU | Our Product | Competitor Product | Marketplace | Competitor Price | Our Price | Diff |",
        "|---|---|---|---|---:|---:|---:|",
        *[
            f"| {c.sku} | {c.our_product_title} | {c.competitor_product} | {c.marketplace_or_website} | \${c.competitor_price:,.2f} | \${c.our_price:,.2f} | {c.price_difference:+.2f} ({c.price_difference_pct:+.1f}%) |"
            for c in competitors
        ],
        "",
        "### Competitive Insights",
        *[f"- **{c.sku}:** {c.competitive_insight} *({c.our_price_source})*" for c in competitors],
        "",
    ]

    report_path = out_dir / "final_report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")

    sales_md_path = out_dir / "sales_analysis.md"
    sales_md_path.write_text("\n".join(lines[: lines.index("## 3. Product Content Generation")]), encoding="utf-8")

    logger.info("All final outputs written to %s", out_dir)
    return {"final_report_path": str(report_path)}
