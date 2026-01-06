"""
Command-line helper to build and export the legal clause Graph RAG structure.

Usage:
    python scripts/build_legal_graph.py \\
        --excel data/案例1 legal_clauses-反馈.xlsx \\
        --output data/graph/legal_graph.json
"""

import argparse

from graph_rag.builder import GraphConfig, LegalGraphBuilder
from graph_rag.triple_extractor import LegalTripleExtractor, TripleExtractionConfig


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build legal Graph RAG dataset.")
    parser.add_argument("--excel", required=True, help="Excel file containing legal clauses.")
    parser.add_argument(
        "--output",
        required=True,
        help="Destination JSON file for the exported graph.",
    )
    parser.add_argument(
        "--similarity-threshold",
        type=float,
        default=0.35,
        help="Cosine similarity threshold for clause-to-clause semantic edges.",
    )
    parser.add_argument(
        "--max-neighbors",
        type=int,
        default=5,
        help="Max semantic neighbors per clause.",
    )
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Enable LLM-based triple extraction to enrich the graph.",
    )
    parser.add_argument(
        "--max-triples",
        type=int,
        default=8,
        help="Maximum triples extracted per clause when --use-llm is enabled.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    config = GraphConfig(
        clause_similarity_threshold=args.similarity_threshold,
        max_neighbors_per_clause=args.max_neighbors,
    )

    triple_extractor = None
    if args.use_llm:
        triple_extractor = LegalTripleExtractor(
            TripleExtractionConfig(max_triples=args.max_triples)
        )

    builder = LegalGraphBuilder(config=config, triple_extractor=triple_extractor)
    graph = builder.build_from_excel(args.excel)
    builder.export(args.output)

    node_count = graph.number_of_nodes()
    edge_count = graph.number_of_edges()
    print(f"Graph exported to {args.output}")
    print(f"Nodes: {node_count}, Edges: {edge_count}")


if __name__ == "__main__":
    main()

