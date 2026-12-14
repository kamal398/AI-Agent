"""Node 2: Sales analysis across ~10,700 order lines."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from src.models import PipelineState, SalesAnalysisResult, SkuSalesMetric
from src.utils import get_chat_model, get_logger, retry_with_backoff


def _to_sku_metrics(df: pd.DataFrame) -> List[SkuSalesMetric]:
    metrics: List[SkuSalesMetric] = []
    for _, r in df.iterrows():
        metrics.append(
            SkuSalesMetric(
                masked_sku=str(r["Masked SKU"]),
                total_revenue=round(float(r["total_revenue"]), 2),
                units_sold=int(r["units_sold"]),
                order_count=int(r["order_count"]),
                avg_unit_price=round(float(r["avg_unit_price"]), 2),
                vendor_type=str(r["vendor_type"]),
            )
        )
    return metrics


def _synthesize_deterministic_insights(
    total_sales: float,
    units_sold: int,
    total_orders: int,
    aov: float,
    top_rev: List[SkuSalesMetric],
    low_count: int,
    non_moving_count: int,
    channel_stats: Dict[str, Dict[str, float]],
    carrier_stats: Dict[str, Dict[str, float]],
    top_customers: Dict[str, float],
    cleaning_report: Any,
) -> List[str]:
    top_sku = top_rev[0] if top_rev else None
    top_10_rev = sum(s.total_revenue for s in top_rev[:10])
    top_10_share = (top_10_rev / total_sales * 100) if total_sales else 0.0

    wh = channel_stats.get("WareHouse", {})
    imp = channel_stats.get("Import", {})
    wh_share = (wh.get("revenue", 0) / total_sales * 100) if total_sales else 0.0
    imp_share = (imp.get("revenue", 0) / total_sales * 100) if total_sales else 0.0

    unmapped = carrier_stats.get("Unmapped", {})
    unmapped_rev = unmapped.get("revenue", 0)
    unmapped_pct = (unmapped_rev / total_sales * 100) if total_sales else 0.0

    top_cust_name, top_cust_rev = next(iter(top_customers.items()), ("N/A", 0.0))
    top_cust_share = (top_cust_rev / total_sales * 100) if total_sales else 0.0

    return [
        (
            f"Revenue concentration in hero SKUs: The top 10 SKUs generated \${top_10_rev:,.2f} "
            f"({top_10_share:.1f}% of \${total_sales:,.2f} total sales), led by {top_sku.masked_sku if top_sku else 'N/A'} "
            f"(\${top_sku.total_revenue:,.2f} across {top_sku.units_sold:,} units)."
        ),
        (
            f"Long-tail SKU sprawl: {low_count:,} SKUs sold only 1 unit over the 2-month period and "
            f"{non_moving_count} SKUs recorded 0 net units sold (only cancelled/pending/\$0 lines), "
            "indicating opportunities to rationalize slow-moving catalog items or bundle them with top sellers."
        ),
        (
            f"Fulfilment channel split: WareHouse fulfilment drives {wh_share:.1f}% of revenue "
            f"(\${wh.get('revenue', 0):,.2f}) while Import accounts for {imp_share:.1f}% "
            f"(\${imp.get('revenue', 0):,.2f}), showing strong reliance on stocked domestic inventory."
        ),
        (
            f"Carrier mapping gap: {int(unmapped.get('lines', 0)):,} valid order lines "
            f"({unmapped_pct:.1f}% of revenue, \${unmapped_rev:,.2f}) have 'Carrier Not Mapped', "
            "which limits freight-cost auditing and delivery SLA tracking across marketplace orders."
        ),
        (
            f"Customer concentration & order economics: Across {total_orders:,} valid orders "
            f"({units_sold:,} units, AOV \${aov:,.2f}), top account '{top_cust_name}' contributes "
            f"{top_cust_share:.1f}% of total revenue (\${top_cust_rev:,.2f}); meanwhile "
            f"{cleaning_report.cancelled_rows_excluded} cancelled lines represent lost demand worth investigating."
        ),
    ]


def sales_analysis_node(state: PipelineState) -> Dict[str, Any]:
    """Compute sales KPIs, top/low/non-moving SKUs, and 3-5 business insights."""
    logger = get_logger("sales_analysis")
    records = state["sales_df_records"]
    cleaning_report = state["cleaning_report"]
    df = pd.DataFrame(records)

    total_sales = float(df["amount"].sum())
    units_sold = int(df["quantity"].sum())
    total_valid_orders = int(df["orderId"].nunique())
    total_valid_lines = len(df)
    aov = total_sales / total_valid_orders if total_valid_orders else 0.0

    sku_agg = (
        df.groupby("Masked SKU", as_index=False)
        .agg(
            total_revenue=("amount", "sum"),
            units_sold=("quantity", "sum"),
            order_count=("orderId", "nunique"),
            avg_unit_price=("price", "mean"),
            vendor_type=("vendorType", "first"),
        )
    )

    top_by_rev = _to_sku_metrics(sku_agg.sort_values("total_revenue", ascending=False).head(10))
    top_by_units = _to_sku_metrics(sku_agg.sort_values("units_sold", ascending=False).head(10))

    # Low moving: 1-unit SKUs sorted by lowest revenue
    low_df = sku_agg[sku_agg["units_sold"] == 1].sort_values("total_revenue", ascending=True)
    low_moving = _to_sku_metrics(low_df.head(15))

    # Non-moving: SKUs that appeared in raw sales_df ONLY in cancelled/pending/$0 lines
    non_moving_meta = state.get("non_moving_meta", [])
    non_moving = [
        SkuSalesMetric(
            masked_sku=str(r["Masked SKU"]),
            total_revenue=0.0,
            units_sold=0,
            order_count=int(r["order_count"]),
            avg_unit_price=round(float(r["avg_unit_price"]), 2),
            vendor_type=str(r["vendor_type"]),
        )
        for r in non_moving_meta[:15]
    ]

    # Channel breakdown
    ch_agg = df.groupby("Vendor", as_index=False).agg(
        revenue=("amount", "sum"), units=("quantity", "sum"), lines=("orderId", "count")
    )
    channel_stats = {
        r["Vendor"]: {
            "revenue": round(float(r["revenue"]), 2),
            "units": float(r["units"]),
            "lines": float(r["lines"]),
        }
        for _, r in ch_agg.iterrows()
    }

    # Carrier breakdown
    ca_agg = df.groupby("shippingCarrier", as_index=False).agg(
        revenue=("amount", "sum"), units=("quantity", "sum"), lines=("orderId", "count")
    )
    carrier_stats = {
        r["shippingCarrier"]: {
            "revenue": round(float(r["revenue"]), 2),
            "units": float(r["units"]),
            "lines": float(r["lines"]),
        }
        for _, r in ca_agg.iterrows()
    }

    # Top customers
    cust_agg = (
        df.groupby("Customer Name", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
        .head(10)
    )
    top_customers = {r["Customer Name"]: round(float(r["amount"]), 2) for _, r in cust_agg.iterrows()}

    insights = _synthesize_deterministic_insights(
        total_sales=total_sales,
        units_sold=units_sold,
        total_orders=total_valid_orders,
        aov=aov,
        top_rev=top_by_rev,
        low_count=len(low_df),
        non_moving_count=len(non_moving_meta),
        channel_stats=channel_stats,
        carrier_stats=carrier_stats,
        top_customers=top_customers,
        cleaning_report=cleaning_report,
    )

    # Optionally polish insights with LLM if available (keeping exact numbers grounded)
    llm, provider_label = get_chat_model(state.get("llm_provider", "auto"), state.get("llm_model"))
    if llm is not None:
        try:
            @retry_with_backoff(max_retries=2, base_delay=1.0)
            def _polish_insights() -> List[str]:
                from pydantic import BaseModel, Field

                class InsightsOut(BaseModel):
                    insights: List[str] = Field(..., min_length=4, max_length=5)

                structured = llm.with_structured_output(InsightsOut)
                prompt = (
                    "You are a senior e-commerce retail analyst. Rewrite these 5 data-backed business insights "
                    "into crisp executive bullet points WITHOUT changing any numbers, percentages, or SKU names:\n\n"
                    + "\n".join(f"- {x}" for x in insights)
                )
                res = structured.invoke(prompt)
                return res.insights

            polished = _polish_insights()
            if polished and len(polished) >= 3:
                cleaned = [p.lstrip("•-* ").strip() for p in polished]
                # Keep deterministic insights if LLM dropped/altered key numbers (e.g. non_moving_count)
                if str(len(non_moving_meta)) in " ".join(cleaned):
                    insights = cleaned
        except Exception as exc:
            logger.warning("LLM insight polishing skipped (%s); using deterministic insights.", exc)

    result = SalesAnalysisResult(
        date_range_start=str(df["orderDate"].min()),
        date_range_end=str(df["orderDate"].max()),
        total_sales=round(total_sales, 2),
        units_sold=units_sold,
        total_valid_orders=total_valid_orders,
        total_valid_lines=total_valid_lines,
        average_order_value=round(aov, 2),
        top_performing_skus_by_revenue=top_by_rev,
        top_performing_skus_by_units=top_by_units,
        low_moving_skus=low_moving,
        non_moving_skus=non_moving,
        sales_by_fulfilment_channel=channel_stats,
        sales_by_carrier=carrier_stats,
        top_customers=top_customers,
        business_insights=insights,
    )

    logger.info(
        "Sales analysis complete: $%.2f total sales, %d units across %d valid orders.",
        result.total_sales,
        result.units_sold,
        result.total_valid_orders,
    )
    return {"sales_analysis": result}
