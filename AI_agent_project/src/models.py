"""Pydantic schemas and LangGraph state definition for the e-commerce pipeline."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict
from pydantic import BaseModel, Field


class CleanedVendorProduct(BaseModel):
    """Cleaned and normalized representation of a single vendor SKU."""

    sku: str
    masked_sku: str
    vendor_name: str
    brand: str
    category: str
    color: str
    material_used: str
    assembly_required: str
    image_url: str
    bullets: List[str] = Field(default_factory=list)
    dimensions_text: Optional[str] = None
    collection_name: Optional[str] = None
    style: Optional[str] = None
    weight_capacity: Optional[str] = None
    product_weight_lbs: Optional[float] = None
    product_dimensions_in: Optional[str] = None
    shipping_cartons: int = 0
    total_ship_weight_lbs: float = 0.0


class ProductAttributes(BaseModel):
    """Structured marketplace attributes surfaced on a listing."""

    brand: str
    color: str
    material: str
    assembly_required: str
    dimensions: str
    weight: Optional[str] = None
    weight_capacity: Optional[str] = None
    style: Optional[str] = None
    collection: Optional[str] = None
    shipping_cartons: int = 1
    shipping_weight_lbs: Optional[float] = None


class ProductListing(BaseModel):
    """Marketplace-ready product content for a single SKU."""

    sku: str
    product_title: str = Field(..., min_length=10, max_length=200)
    product_description: str = Field(..., min_length=40)
    key_features: List[str] = Field(..., min_length=5, max_length=5)
    important_attributes: ProductAttributes
    generation_method: str = "llm"


class LifestyleImageResult(BaseModel):
    """Result of lifestyle image generation for a single SKU."""

    sku: str
    source_url: str
    output_path: str
    backend_used: str
    status: str
    error: Optional[str] = None


class CompetitorBenchmark(BaseModel):
    """Competitor benchmarking record for a selected SKU."""

    sku: str
    our_product_title: str
    category_segment: str
    competitor_product: str
    marketplace_or_website: str
    competitor_price: float
    our_price: float
    our_price_source: str
    price_difference: float
    price_difference_pct: float
    competitive_insight: str


class SkuSalesMetric(BaseModel):
    """Aggregated sales metric for a single SKU."""

    masked_sku: str
    total_revenue: float
    units_sold: int
    order_count: int
    avg_unit_price: float
    vendor_type: str


class DataCleaningReport(BaseModel):
    """Audit trail of data cleaning applied to both workbook sheets."""

    vendor_rows_raw: int
    vendor_rows_cleaned: int
    avg_non_empty_bullets: float
    sales_rows_raw: int
    sales_rows_valid: int
    cancelled_rows_excluded: int
    pending_rows_excluded: int
    zero_price_rows_excluded: int
    unmapped_carrier_rows_normalized: int
    oj_shipping_rows_included: int
    notes: List[str] = Field(default_factory=list)


class SalesAnalysisResult(BaseModel):
    """Complete sales analysis output."""

    date_range_start: str
    date_range_end: str
    total_sales: float
    units_sold: int
    total_valid_orders: int
    total_valid_lines: int
    average_order_value: float
    top_performing_skus_by_revenue: List[SkuSalesMetric]
    top_performing_skus_by_units: List[SkuSalesMetric]
    low_moving_skus: List[SkuSalesMetric]
    non_moving_skus: List[SkuSalesMetric]
    sales_by_fulfilment_channel: Dict[str, Dict[str, float]]
    sales_by_carrier: Dict[str, Dict[str, float]]
    top_customers: Dict[str, float]
    business_insights: List[str]


class PipelineState(TypedDict, total=False):
    """Shared LangGraph state passed between pipeline nodes."""

    input_path: str
    output_dir: str
    llm_provider: str
    llm_model: str
    image_backend: str
    image_limit: Optional[int]
    competitor_limit: int
    skip_web_search: bool

    cleaning_report: DataCleaningReport
    vendor_products: List[CleanedVendorProduct]
    sales_df_records: List[Dict[str, Any]]
    non_moving_meta: List[Dict[str, Any]]
    sales_analysis: SalesAnalysisResult
    product_listings: List[ProductListing]
    image_results: List[LifestyleImageResult]
    competitor_benchmarks: List[CompetitorBenchmark]
    final_report_path: str
    errors: List[str]
