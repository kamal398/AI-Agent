"""Node 4: Automated lifestyle image generation from Image URL 1."""

from __future__ import annotations

import io
import os
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Tuple

import requests
from PIL import Image, ImageDraw, ImageFilter

from src.models import CleanedVendorProduct, LifestyleImageResult, PipelineState
from src.utils import get_logger, retry_with_backoff


@retry_with_backoff(max_retries=3, base_delay=1.0)
def _download_image(url: str) -> Image.Image:
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    return Image.open(io.BytesIO(resp.content)).convert("RGBA")


def _remove_studio_background(img: Image.Image, white_thresh: int = 238) -> Image.Image:
    """
    Remove studio white background using edge-connected flood-fill so white
    furniture surfaces inside the product silhouette are preserved.
    """
    w, h = img.size
    px = img.load()
    visited = bytearray(w * h)
    q: deque[Tuple[int, int]] = deque()

    def is_bg(r: int, g: int, b: int) -> bool:
        return r >= white_thresh and g >= white_thresh and b >= white_thresh

    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_bg(r, g, b):
                idx = y * w + x
                if not visited[idx]:
                    visited[idx] = 1
                    q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if is_bg(r, g, b):
                idx = y * w + x
                if not visited[idx]:
                    visited[idx] = 1
                    q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (255, 255, 255, 0)
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                nidx = ny * w + nx
                if not visited[nidx]:
                    r, g, b, _ = px[nx, ny]
                    if is_bg(r, g, b):
                        visited[nidx] = 1
                        q.append((nx, ny))

    # Slight alpha feathering on edges for cleaner blending
    alpha = img.split()[3].filter(ImageFilter.GaussianBlur(radius=0.8))
    img.putalpha(alpha)

    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    return img


def _render_room_backdrop(size: Tuple[int, int], category_hint: str, color_hint: str) -> Tuple[Image.Image, int]:
    """Render a clean, warm interior room backdrop (wall, window light, baseboard, wood floor)."""
    W, H = size
    horizon_y = int(H * 0.62)
    scene = Image.new("RGBA", (W, H), (242, 238, 232, 255))
    draw = ImageDraw.Draw(scene)

    # Wall gradient (warm plaster / alabaster, slightly cooler if product is white)
    is_white_item = "white" in color_hint.lower()
    wall_top = (224, 218, 208) if is_white_item else (238, 233, 225)
    wall_bot = (210, 203, 192) if is_white_item else (224, 217, 207)

    for y in range(horizon_y):
        t = y / max(1, horizon_y)
        r = int(wall_top[0] * (1 - t) + wall_bot[0] * t)
        g = int(wall_top[1] * (1 - t) + wall_bot[1] * t)
        b = int(wall_top[2] * (1 - t) + wall_bot[2] * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    # Subtle sunlit window wash on left wall
    light = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(light)
    ldraw.polygon([(0, 0), (int(W * 0.45), 0), (int(W * 0.68), horizon_y), (0, horizon_y)],
                  fill=(255, 250, 235, 38))
    light = light.filter(ImageFilter.GaussianBlur(radius=35))
    scene = Image.alpha_composite(scene, light)
    draw = ImageDraw.Draw(scene)

    # Baseboard trim
    draw.rectangle([0, horizon_y - 18, W, horizon_y], fill=(246, 244, 240, 255))
    draw.line([(0, horizon_y - 18), (W, horizon_y - 18)], fill=(195, 188, 178, 255), width=2)

    # Hardwood floor with subtle plank lines
    floor_top = (182, 152, 120)
    floor_bot = (146, 118, 90)
    floor_h = H - horizon_y
    for y in range(horizon_y, H):
        t = (y - horizon_y) / max(1, floor_h)
        r = int(floor_top[0] * (1 - t) + floor_bot[0] * t)
        g = int(floor_top[1] * (1 - t) + floor_bot[1] * t)
        b = int(floor_top[2] * (1 - t) + floor_bot[2] * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    # Perspective plank seams
    for i in range(-4, 10):
        x_top = int(W * 0.5 + i * 110)
        x_bot = int(W * 0.5 + i * 210)
        draw.line([(x_top, horizon_y), (x_bot, H)], fill=(125, 98, 72, 95), width=2)

    # Subtle neutral woven area rug for living room items
    if "dresser" not in category_hint.lower():
        rug_top = int(horizon_y + floor_h * 0.14)
        rug_bot = int(H - floor_h * 0.10)
        rug_poly = [
            (int(W * 0.14), rug_top),
            (int(W * 0.86), rug_top),
            (int(W * 0.94), rug_bot),
            (int(W * 0.06), rug_bot),
        ]
        draw.polygon(rug_poly, fill=(228, 222, 212, 255), outline=(198, 190, 178, 255))

    # Minimalist framed wall art on upper right
    art_x1, art_y1, art_x2, art_y2 = int(W * 0.72), int(H * 0.10), int(W * 0.88), int(H * 0.34)
    draw.rectangle([art_x1, art_y1, art_x2, art_y2], fill=(248, 246, 242, 255), outline=(90, 75, 62, 255), width=4)
    draw.rectangle([art_x1 + 14, art_y1 + 14, art_x2 - 14, art_y2 - 14], fill=(212, 205, 194, 255))

    return scene, horizon_y


def _compose_lifestyle_local(src_img: Image.Image, product: CleanedVendorProduct) -> Image.Image:
    """Composite the cut-out product onto a realistic interior room with contact shadow."""
    canvas_size = (1024, 1024)
    W, H = canvas_size
    hint = " ".join(product.bullets[:1])
    scene, horizon_y = _render_room_backdrop(canvas_size, hint, product.color)

    cutout = _remove_studio_background(src_img)
    cw, ch = cutout.size

    # Scale product to fit naturally in the room
    max_w = int(W * 0.66)
    max_h = int(H * 0.56)
    scale = min(max_w / max(1, cw), max_h / max(1, ch))
    new_w, new_h = max(1, int(cw * scale)), max(1, int(ch * scale))
    cutout_resized = cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)

    pos_x = (W - new_w) // 2
    # Ground the bottom of the furniture onto the floor plane below the baseboard
    floor_anchor_y = int(H * 0.84)
    pos_y = floor_anchor_y - new_h
    if pos_y < int(H * 0.16):
        pos_y = int(H * 0.16)
        floor_anchor_y = pos_y + new_h

    # Soft contact shadow under the product
    shadow = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.ellipse(
        [
            pos_x + int(new_w * 0.06),
            floor_anchor_y - 26,
            pos_x + int(new_w * 0.94),
            floor_anchor_y + 24,
        ],
        fill=(35, 28, 22, 115),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=18))
    scene = Image.alpha_composite(scene, shadow)

    scene.paste(cutout_resized, (pos_x, pos_y), cutout_resized)
    return scene.convert("RGB")


@retry_with_backoff(max_retries=2, base_delay=1.5)
def _generate_openai_lifestyle(src_img: Image.Image, product: CleanedVendorProduct) -> Image.Image:
    from openai import OpenAI

    client = OpenAI()
    buf = io.BytesIO()
    src_img.save(buf, format="PNG")
    buf.seek(0)
    buf.name = f"{product.sku}.png"

    item_desc = product.bullets[0] if product.bullets else product.category
    prompt = (
        f"Place this exact {product.color} {item_desc} in a photorealistic modern interior room "
        "with warm natural daylight, hardwood floor, neutral walls, and tasteful decor. "
        "Keep the furniture piece's exact shape, color, upholstery, and details unchanged."
    )
    resp = client.images.edit(model="gpt-image-1", image=buf, prompt=prompt, size="1024x1024")
    import base64

    b64 = resp.data[0].b64_json
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def lifestyle_image_node(state: PipelineState) -> Dict[str, Any]:
    """Generate SKU-named lifestyle images from Image URL 1 for vendor products."""
    logger = get_logger("lifestyle_images")
    products = state["vendor_products"]
    out_dir = Path(state["output_dir"]) / "images"
    out_dir.mkdir(parents=True, exist_ok=True)

    backend = state.get("image_backend", "auto")
    limit = state.get("image_limit")
    target_products = products[:limit] if limit else products

    use_openai = backend == "openai" or (backend == "auto" and bool(os.getenv("OPENAI_API_KEY")))
    results: List[LifestyleImageResult] = []

    for p in target_products:
        out_path = out_dir / f"{p.sku}.png"
        try:
            src_img = _download_image(p.image_url)
            used_backend = "local_pil_compositor"
            if use_openai:
                try:
                    final_img = _generate_openai_lifestyle(src_img, p)
                    used_backend = "openai:gpt-image-1"
                except Exception as exc:
                    logger.warning("OpenAI image edit failed for %s (%s); falling back to local compositor.", p.sku, exc)
                    final_img = _compose_lifestyle_local(src_img, p)
            else:
                final_img = _compose_lifestyle_local(src_img, p)

            final_img.save(out_path, format="PNG", optimize=True)
            results.append(
                LifestyleImageResult(
                    sku=p.sku,
                    source_url=p.image_url,
                    output_path=str(out_path),
                    backend_used=used_backend,
                    status="success",
                )
            )
        except Exception as exc:
            logger.error("Image generation failed for %s: %s", p.sku, exc)
            results.append(
                LifestyleImageResult(
                    sku=p.sku,
                    source_url=p.image_url,
                    output_path=str(out_path),
                    backend_used="failed",
                    status="failed",
                    error=str(exc),
                )
            )

    ok_count = sum(1 for r in results if r.status == "success")
    logger.info("Lifestyle images generated: %d/%d saved to %s", ok_count, len(results), out_dir)
    return {"image_results": results}
