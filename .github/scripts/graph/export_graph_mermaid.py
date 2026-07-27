#!/usr/bin/env python3
"""Export graph json to Mermaid flowchart."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _sanitize_node_id(node_id: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9_]", "_", node_id)
    if not text:
        return "node"
    if text[0].isdigit():
        return f"n_{text}"
    return text


def _sanitize_label(label: str) -> str:
    return str(label).replace('"', "'")


def _edge_style(edge_type: str) -> str:
    mapping = {
        "COVERS": "-->|covers|",
        "EXECUTED_AS": "-->|executes|",
        "FAILS_WITH": "-->|fails_with|",
        "INCLUDED_IN_REPORT": "-->|reported_in|",
        "NEXT_ITERATION": "-->|next|",
        "ITERATION_SNAPSHOT": "-.->|snapshot|",
    }
    return mapping.get(edge_type, "-->|rel|")


def _render_mermaid(payload: dict[str, Any], direction: str) -> str:
    nodes = payload.get("nodes") if isinstance(payload, dict) else []
    edges = payload.get("edges") if isinstance(payload, dict) else []

    if not isinstance(nodes, list):
        nodes = []
    if not isinstance(edges, list):
        edges = []

    lines: list[str] = [f"flowchart {direction}"]
    id_map: dict[str, str] = {}

    for node in nodes:
        if not isinstance(node, dict):
            continue
        raw_id = str(node.get("id") or "").strip()
        label = str(node.get("label") or raw_id).strip() or raw_id
        node_type = str(node.get("type") or "node").strip()
        if not raw_id:
            continue

        mermaid_id = _sanitize_node_id(raw_id)
        id_map[raw_id] = mermaid_id
        lines.append(f"  {mermaid_id}[\"{_sanitize_label(label)}\"]")
        lines.append(f"  class {mermaid_id} {node_type};")

    for edge in edges:
        if not isinstance(edge, dict):
            continue
        source = str(edge.get("source") or "").strip()
        target = str(edge.get("target") or "").strip()
        edge_type = str(edge.get("type") or "").strip()
        if source not in id_map or target not in id_map:
            continue
        link = _edge_style(edge_type)
        lines.append(f"  {id_map[source]} {link} {id_map[target]}")

    lines.extend(
        [
            "  classDef feature fill:#d9f6ff,stroke:#007ea7,stroke-width:1px;",
            "  classDef tcid fill:#fff6d9,stroke:#a67400,stroke-width:1px;",
            "  classDef execution fill:#e9f8e9,stroke:#2f7d32,stroke-width:1px;",
            "  classDef defect fill:#ffe6e6,stroke:#a30000,stroke-width:1px;",
            "  classDef report fill:#f2ecff,stroke:#5a3ea6,stroke-width:1px;",
            "  classDef loop_iteration fill:#eceff3,stroke:#4b5563,stroke-width:1px;",
            "  classDef node fill:#f5f5f5,stroke:#888,stroke-width:1px;",
        ]
    )

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export graph json to Mermaid flowchart")
    parser.add_argument("graph_path", help="Path to graph json file")
    parser.add_argument("--output", help="Path to output .mmd file (defaults near graph file)")
    parser.add_argument("--direction", choices=["LR", "TB"], default="LR", help="Mermaid flow direction")
    parser.add_argument("--stdout", action="store_true", help="Print Mermaid text to stdout")
    args = parser.parse_args(argv)

    graph_path = Path(args.graph_path).expanduser().resolve()
    if not graph_path.exists():
        print(json.dumps({"status": "error", "message": f"Graph file not found: {graph_path}"}, ensure_ascii=False))
        return 1

    payload = _read_json(graph_path, {})
    if not isinstance(payload, dict):
        print(json.dumps({"status": "error", "message": "Invalid graph payload"}, ensure_ascii=False))
        return 1

    mermaid = _render_mermaid(payload, direction=args.direction)

    output_path = Path(args.output).expanduser().resolve() if args.output else graph_path.with_name("_graph.mmd")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(mermaid, encoding="utf-8")

    if args.stdout:
        print(mermaid, end="")

    print(
        json.dumps(
            {
                "status": "ok",
                "outputPath": str(output_path),
                "direction": args.direction,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
