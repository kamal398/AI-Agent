"""Single-command entry point for the E-Commerce AI Agent Pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> bool:  # type: ignore[misc]
        return False

from src.graph import build_pipeline_graph
from src.utils import get_logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="End-to-end AI agent pipeline for e-commerce content, lifestyle images, competitor benchmarking, and sales analysis."
    )
    parser.add_argument(
        "--input",
        default="test_data.xlsx",
        help="Path to input Excel workbook (default: test_data.xlsx)",
    )
    parser.add_argument("--output-dir", default="output", help="Directory for generated outputs (default: output)")
    parser.add_argument(
        "--llm-provider",
        default="auto",
        choices=["auto", "openai", "ollama", "none"],
        help="LLM backend for content generation & insight polishing (default: auto)",
    )
    parser.add_argument("--llm-model", default=None, help="Optional model name override")
    parser.add_argument(
        "--image-backend",
        default="auto",
        choices=["auto", "local", "openai"],
        help="Lifestyle image backend (default: auto)",
    )
    parser.add_argument("--image-limit", type=int, default=None, help="Optional max number of SKUs for image generation")
    parser.add_argument("--competitor-limit", type=int, default=6, help="Number of SKUs to benchmark (default: 6)")
    parser.add_argument("--skip-web-search", action="store_true", help="Use offline market benchmarks instead of live search")
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()
    logger = get_logger("main")

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    app = build_pipeline_graph()
    initial_state = {
        "input_path": str(input_path),
        "output_dir": args.output_dir,
        "llm_provider": args.llm_provider,
        "llm_model": args.llm_model,
        "image_backend": args.image_backend,
        "image_limit": args.image_limit,
        "competitor_limit": args.competitor_limit,
        "skip_web_search": args.skip_web_search,
        "errors": [],
    }

    logger.info("Starting LangGraph e-commerce pipeline for %s", input_path)
    final_state = app.invoke(initial_state)
    logger.info("Pipeline finished successfully. Report: %s", final_state.get("final_report_path"))


if __name__ == "__main__":
    main()
