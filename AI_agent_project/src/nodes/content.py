"""Node 3: Marketplace-ready product content generation for all 25 vendor SKUs."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from src.models import (
    CleanedVendorProduct,
    PipelineState,
    ProductAttributes,
    ProductListing,
)
from src.utils import get_chat_model, get_logger, retry_with_backoff

_FORBIDDEN_PATTERNS = (
    "lorem",
    "placeholder",
    "tbd",
    "insert ",
    "[insert",
    "xxx",
    "coming soon",
)


class _LLMContentOut(BaseModel):
    product_title: str = Field(..., description="Concise marketplace-ready title (< 150 chars)")
    product_description: str = Field(
        ..., description="2-3 complete sentences grounded strictly in vendor bullets."
    )
    key_features: List[str] = Field(
        ..., min_length=5, max_length=5, description="Exactly 5 complete feature bullet points."
    )


def _ensure_period(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    if not t:
        return t
    if t.endswith("..."):
        t = t[:-3].rstrip(" ,;:-")
    if t[-1] not in ".!?":
        t += "."
    return t


def _is_valid_llm_output(out: _LLMContentOut) -> bool:
    combined = " ".join([out.product_title, out.product_description, *out.key_features]).lower()
    if any(pat in combined for pat in _FORBIDDEN_PATTERNS):
        return False
    if len(out.product_title.strip()) < 12 or "..." in out.product_title:
        return False
    if len(out.product_description.strip()) < 45 or out.product_description.strip().endswith("..."):
        return False
    if len(out.key_features) != 5:
        return False
    for feat in out.key_features:
        f = feat.strip()
        if len(f) < 12 or f.endswith("..."):
            return False
    return True


def _build_attributes(p: CleanedVendorProduct) -> ProductAttributes:
    dims = p.dimensions_text or p.product_dimensions_in or "See listing details"
    weight_str = f"{p.product_weight_lbs:g} lbs" if p.product_weight_lbs else None
    return ProductAttributes(
        brand=p.brand,
        color=p.color,
        material=p.material_used,
        assembly_required=p.assembly_required,
        dimensions=dims,
        weight=weight_str,
        weight_capacity=p.weight_capacity,
        style=p.style,
        collection=p.collection_name,
        shipping_cartons=p.shipping_cartons or 1,
        shipping_weight_lbs=p.total_ship_weight_lbs if p.total_ship_weight_lbs > 0 else None,
    )


def _deterministic_listing(p: CleanedVendorProduct) -> ProductListing:
    """Grounded, zero-hallucination fallback builder using only vendor columns & bullets."""
    base_item = p.bullets[0] if p.bullets else p.category
    # Clean leading "One " / "Three piece " into title-case product noun
    noun = re.sub(r"^One\s+", "", base_item, flags=re.IGNORECASE).strip()
    noun_cap = noun[0].upper() + noun[1:] if noun else p.category
    collection_part = f" {p.collection_name}" if p.collection_name else ""
    title = f"{p.brand}{collection_part} {noun_cap}, {p.color}"
    if len(title) > 160:
        title = f"{p.brand} {noun_cap}, {p.color}"[:160].rstrip(" ,")

    # Select 5 distinct, informative feature bullets (skipping bare "Assembly required" if richer ones exist)
    rich_bullets = [
        b for b in p.bullets[1:]
        if b.lower() not in ("assembly required", "no assembly required")
    ]
    selected = rich_bullets[:5]
    while len(selected) < 5 and len(p.bullets) > len(selected):
        selected.append(p.bullets[len(selected)])
    if not selected:
        selected = [
            f"Constructed from {p.material_used}",
            f"Finished in {p.color}",
            f"Assembly required: {p.assembly_required}",
            f"Dimensions: {p.dimensions_text or p.product_dimensions_in or 'Standard'}",
            f"Designed by {p.brand}",
        ]
    features = [_ensure_period(f) for f in selected[:5]]

    desc_sentences = [
        f"Upgrade your living space with the {p.brand} {noun}, finished in {p.color} and crafted from {p.material_used}."
    ]
    if len(rich_bullets) >= 2:
        desc_sentences.append(_ensure_period(rich_bullets[0]))
        desc_sentences.append(_ensure_period(rich_bullets[1]))
    if p.dimensions_text:
        desc_sentences.append(f"Overall dimensions: {p.dimensions_text}.")

    return ProductListing(
        sku=p.sku,
        product_title=title,
        product_description=" ".join(desc_sentences),
        key_features=features,
        important_attributes=_build_attributes(p),
        generation_method="grounded_deterministic",
    )


def content_generation_node(state: PipelineState) -> Dict[str, Any]:
    """Generate marketplace-ready content for all 25 vendor SKUs."""
    logger = get_logger("content_gen")
    products = state["vendor_products"]
    llm, provider_label = get_chat_model(state.get("llm_provider", "auto"), state.get("llm_model"))
    logger.info("Generating content for %d SKUs using %s", len(products), provider_label)

    listings: List[ProductListing] = []
    llm_success = 0

    for p in products:
        attrs = _build_attributes(p)
        listing: ProductListing | None = None

        if llm is not None:
            try:
                @retry_with_backoff(max_retries=2, base_delay=0.8)
                def _call_llm() -> _LLMContentOut:
                    structured = llm.with_structured_output(_LLMContentOut)
                    bullets_block = "\n".join(f"- {b}" for b in p.bullets)
                    prompt = (
                        "You are an e-commerce merchandiser. Return ONLY the structured fields "
                        "STRICTLY from the vendor facts below. Keep product_description to 2-3 short sentences "
                        "(under 65 words). Do NOT invent specs, do NOT write 'Not specified', no placeholders, no ellipses.\n\n"
                        f"SKU: {p.sku}\n"
                        f"Brand: {p.brand}\n"
                        f"Color: {p.color}\n"
                        f"Material: {p.material_used}\n"
                        f"Assembly Required: {p.assembly_required}\n"
                        f"Collection: {p.collection_name or 'N/A'}\n"
                        f"Style: {p.style or 'N/A'}\n"
                        f"Dimensions: {p.dimensions_text or p.product_dimensions_in or 'N/A'}\n"
                        f"Vendor Bullets:\n{bullets_block}\n"
                    )
                    return structured.invoke(prompt)

                out = _call_llm()
                if _is_valid_llm_output(out):
                    listing = ProductListing(
                        sku=p.sku,
                        product_title=out.product_title.strip(),
                        product_description=_ensure_period(out.product_description),
                        key_features=[_ensure_period(f) for f in out.key_features],
                        important_attributes=attrs,
                        generation_method=provider_label,
                    )
                    llm_success += 1
            except Exception as exc:
                logger.warning("LLM content generation failed for %s (%s); using grounded fallback.", p.sku, exc)

        if listing is None:
            listing = _deterministic_listing(p)

        listings.append(listing)

    logger.info("Content generation complete: %d/%d via LLM, %d via grounded fallback.",
                llm_success, len(listings), len(listings) - llm_success)
    return {"product_listings": listings}
