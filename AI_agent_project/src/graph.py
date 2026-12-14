"""LangGraph workflow definition connecting all 6 pipeline nodes."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from src.models import PipelineState
from src.nodes.competitors import competitor_analysis_node
from src.nodes.content import content_generation_node
from src.nodes.images import lifestyle_image_node
from src.nodes.ingest import ingest_and_clean_node
from src.nodes.report import final_output_node
from src.nodes.sales import sales_analysis_node


def build_pipeline_graph():
    """Compile the end-to-end LangGraph e-commerce automation pipeline."""
    graph = StateGraph(PipelineState)

    graph.add_node("ingest_and_clean", ingest_and_clean_node)
    graph.add_node("sales_analysis", sales_analysis_node)
    graph.add_node("content_generation", content_generation_node)
    graph.add_node("lifestyle_images", lifestyle_image_node)
    graph.add_node("competitor_analysis", competitor_analysis_node)
    graph.add_node("final_output", final_output_node)

    graph.add_edge(START, "ingest_and_clean")
    graph.add_edge("ingest_and_clean", "sales_analysis")
    graph.add_edge("sales_analysis", "content_generation")
    graph.add_edge("content_generation", "lifestyle_images")
    graph.add_edge("lifestyle_images", "competitor_analysis")
    graph.add_edge("competitor_analysis", "final_output")
    graph.add_edge("final_output", END)

    return graph.compile()
