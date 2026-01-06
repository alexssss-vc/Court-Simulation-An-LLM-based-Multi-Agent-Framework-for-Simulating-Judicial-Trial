"""
Simple CLI to test the Graph RAG retriever with a natural language query.

Usage:
    python scripts/query_legal_graph.py \\
        --graph data/graph/legal_graph.json \\
        --query "登记在夫妻名下的房屋属于谁？"
"""

import argparse
from pathlib import Path

from graph_rag.retriever import GraphRAGRetriever, RetrievalConfig, load_graph_from_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Query the legal Graph RAG store.")
    parser.add_argument("--graph", required=True, help="Path to exported legal graph JSON.")
    parser.add_argument("--query", required=True, help="Natural language query.")
    parser.add_argument("--top-k", type=int, default=5, help="Number of clauses to return.")
    parser.add_argument(
        "--hops",
        type=int,
        default=2,
        help="Number of graph expansion hops during retrieval.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    graph = load_graph_from_json(args.graph)
    retriever = GraphRAGRetriever(
        graph,
        RetrievalConfig(
            top_k_clauses=args.top_k,
            expansion_hops=args.hops,
        ),
    )
    results = retriever.query(args.query)

    print(f"Top {len(results)} results for query: {args.query}\n")
    for rank, entry in enumerate(results, start=1):
        print(f"[{rank}] 评分: {entry.score:.4f}")
        print(f"     条款: {entry.metadata.get('law_name')} {entry.metadata.get('article_no')}")
        print(f"     节点: {entry.clause_id}")
        print(f"     内容: {entry.text}\n")


if __name__ == "__main__":
    main()

