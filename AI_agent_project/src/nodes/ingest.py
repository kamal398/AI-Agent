"""Node 1: Workbook ingestion and automated data cleaning."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import pandas as pd

from src.models import CleanedVendorProduct, DataCleaningReport, PipelineState
from src.utils import get_logger


def _clean_str(val: Any) -> str:
    if pd.isna(val):
        return ""
    return re.sub(r"\s+", " ", str(val)).strip()


def _clean_material(val: Any) -> str:
    text = _clean_str(val)
    return text.strip(" ,;")


def _parse_vendor_row(row: pd.Series) -> CleanedVendorProduct:
    bullet_cols = [f"Bullet {i}" for i in range(1, 21) if f"Bullet {i}" in row.index]
    raw_bullets = [_clean_str(row[c]) for c in bullet_cols]
    non_empty_bullets = [b for b in raw_bullets if b]

    dimensions_parts: List[str] = []
    collection_name: Optional[str] = None
    style: Optional[str] = None
    weight_capacity: Optional[str] = None
    feature_bullets: List[str] = []

    for b in non_empty_bullets:
        low = b.lower()
        if "in inches" in low or "dimension:" in low:
            dimensions_parts.append(b)
        elif low.startswith("check out our ") and "collection" in low:
            m = re.search(r"check out our\s+(.+?)\s+collection", b, re.IGNORECASE)
            if m:
                collection_name = m.group(1).strip()
        elif "style" in low and len(b.split()) <= 5:
            style = b
        else:
            if "supports " in low and "weight" in low:
                weight_capacity = b
            feature_bullets.append(b)

    cartons = 0
    total_ship_weight = 0.0
    for i in range(1, 9):
        w_col = f"Ship Weight{i}"
        if w_col in row.index and pd.notna(row[w_col]):
            w_val = float(row[w_col])
            if w_val > 0:
                cartons += 1
                total_ship_weight += w_val

    prod_weight = float(row["Weight1"]) if pd.notna(row.get("Weight1")) and float(row["Weight1"]) > 0 else None
    dim1 = _clean_str(row.get("Dim1"))
    if not dim1 and pd.notna(row.get("Length1")):
        dim1 = f"{row['Length1']}x{row['Width1']}x{row['Height1']}"

    return CleanedVendorProduct(
        sku=_clean_str(row["SKU"]),
        masked_sku=_clean_str(row["Masked SKU"]),
        vendor_name=_clean_str(row["Vendor1 Name"]),
        brand=_clean_str(row["Brand"]),
        category=_clean_str(row["Category"]),
        color=_clean_str(row["Color"]),
        material_used=_clean_material(row["Material Used"]),
        assembly_required=_clean_str(row["Assembly Required"]),
        image_url=_clean_str(row["Image URL 1"]),
        bullets=feature_bullets,
        dimensions_text="; ".join(dimensions_parts) if dimensions_parts else None,
        collection_name=collection_name,
        style=style,
        weight_capacity=weight_capacity,
        product_weight_lbs=prod_weight,
        product_dimensions_in=dim1 or None,
        shipping_cartons=cartons,
        total_ship_weight_lbs=round(total_ship_weight, 2),
    )


def ingest_and_clean_node(state: PipelineState) -> Dict[str, Any]:
    """Read test_data.xlsx directly and clean both vendor and sales sheets."""
    logger = get_logger("ingest")
    input_path = state["input_path"]
    logger.info("Reading workbook directly from %s", input_path)

    vendor_df = pd.read_excel(input_path, sheet_name="vendor data")
    sales_df = pd.read_excel(input_path, sheet_name="sales data")

    # 1. Clean vendor sheet
    vendor_products = [_parse_vendor_row(row) for _, row in vendor_df.iterrows()]
    bullet_cols = [f"Bullet {i}" for i in range(1, 21) if f"Bullet {i}" in vendor_df.columns]
    avg_bullets = float(vendor_df[bullet_cols].notna().sum(axis=1).mean())

    # 2. Clean sales sheet
    sales_raw_count = len(sales_df)
    str_cols = [
        "itemName",
        "Masked SKU",
        "Customer Name",
        "orderStatus",
        "shippingCarrier",
        "Vendor",
        "vendorType",
    ]
    for col in str_cols:
        if col in sales_df.columns:
            sales_df[col] = sales_df[col].map(_clean_str)

    unmapped_count = int((sales_df["shippingCarrier"] == "Carrier Not Mapped").sum())
    sales_df["shippingCarrier"] = sales_df["shippingCarrier"].replace({"Carrier Not Mapped": "Unmapped"})

    cancelled_mask = sales_df["orderStatus"].str.lower() == "cancelled"
    pending_mask = sales_df["orderStatus"].str.lower() == "pending"
    oj_shipping_mask = sales_df["orderStatus"].str.lower() == "oj shipping"

    cancelled_count = int(cancelled_mask.sum())
    pending_count = int(pending_mask.sum())
    oj_shipping_count = int(oj_shipping_mask.sum())

    # Valid statuses = Processed + OJ Shipping (in-transit fulfilled orders)
    active_df = sales_df[~(cancelled_mask | pending_mask)].copy()
    zero_price_mask = (active_df["price"] <= 0) | (active_df["amount"] <= 0) | (active_df["quantity"] <= 0)
    zero_price_count = int(zero_price_mask.sum())
    valid_df = active_df[~zero_price_mask].copy()

    # Track SKUs that appeared in sales_df ONLY in excluded rows (0 net units sold)
    all_sales_skus = set(sales_df["Masked SKU"].unique())
    valid_sales_skus = set(valid_df["Masked SKU"].unique())
    zero_movement_skus = sorted(all_sales_skus - valid_sales_skus)

    valid_df["orderDate"] = pd.to_datetime(valid_df["orderDate"]).dt.strftime("%Y-%m-%d")

    cleaning_report = DataCleaningReport(
        vendor_rows_raw=len(vendor_df),
        vendor_rows_cleaned=len(vendor_products),
        avg_non_empty_bullets=round(avg_bullets, 2),
        sales_rows_raw=sales_raw_count,
        sales_rows_valid=len(valid_df),
        cancelled_rows_excluded=cancelled_count,
        pending_rows_excluded=pending_count,
        zero_price_rows_excluded=zero_price_count,
        unmapped_carrier_rows_normalized=unmapped_count,
        oj_shipping_rows_included=oj_shipping_count,
        notes=[
            f"Collapsed ragged Bullet 1-20 columns (avg {avg_bullets:.1f} non-empty bullets/SKU) and stripped trailing punctuation in Material Used.",
            f"Excluded {cancelled_count} Cancelled lines (including all {int((sales_df['quantity'] <= 0).sum())} zero-quantity lines) and {pending_count} Pending lines from recognized sales.",
            f"Excluded {zero_price_count} active lines with price <= 0 or amount <= 0 (likely replacements/samples) from revenue totals.",
            f"Included {oj_shipping_count} 'OJ Shipping' (in-transit) lines alongside 'Processed' lines.",
            f"Normalized {unmapped_count} 'Carrier Not Mapped' entries to 'Unmapped' without dropping their revenue.",
            f"Stripped leading/trailing whitespace from Customer Name and SKU fields; identified {len(zero_movement_skus)} SKUs with 0 net units sold.",
        ],
    )

    logger.info(
        "Cleaned %d vendor SKUs and %d/%d valid sales lines.",
        len(vendor_products),
        len(valid_df),
        sales_raw_count,
    )

    # Store zero-movement SKUs metadata alongside valid records
    records = valid_df.to_dict(orient="records")
    # Also compute raw cancelled/pending summary for non-moving SKUs
    excluded_df = sales_df[sales_df["Masked SKU"].isin(zero_movement_skus)]
    non_moving_summary = (
        excluded_df.groupby("Masked SKU", as_index=False)
        .agg(
            order_count=("orderId", "nunique"),
            avg_unit_price=("price", "mean"),
            vendor_type=("vendorType", "first"),
        )
        .to_dict(orient="records")
    )

    return {
        "cleaning_report": cleaning_report,
        "vendor_products": vendor_products,
        "sales_df_records": records,
        "non_moving_meta": non_moving_summary,
    }
