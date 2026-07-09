from __future__ import annotations

import argparse
import json
from pathlib import Path

from .graph import export_initial_graph


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the initial Master Data Management Operations Knowledge Graph.")
    parser.add_argument("--json", type=Path, default=Path("graph/mdm_operations_graph.json"), help="JSON graph output path")
    parser.add_argument("--graphml", type=Path, default=Path("graph/mdm_operations_graph.graphml"), help="GraphML output path")
    args = parser.parse_args()

    graph = export_initial_graph(args.json, args.graphml)
    print(
        json.dumps(
            {
                "nodes": len(graph.nodes),
                "relationships": len(graph.relationships),
                "json": str(args.json),
                "graphml": str(args.graphml),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
