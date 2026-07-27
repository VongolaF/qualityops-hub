#!/usr/bin/env python3
"""Validate graph artifacts for one QA run directory."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


KNOWN_NODE_TYPES = {
    "feature",
    "tcid",
    "execution",
    "defect",
    "report",
    "loop_iteration",
}

KNOWN_EDGE_TYPES = {
    "COVERS",
    "EXECUTED_AS",
    "FAILS_WITH",
    "INCLUDED_IN_REPORT",
    "NEXT_ITERATION",
    "ITERATION_SNAPSHOT",
}


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _load_builder():
    scripts_dir = Path(__file__).resolve().parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import build_graph_model

    return build_graph_model


def _validate_graph_payload(payload: dict[str, Any]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []

    nodes = payload.get("nodes") if isinstance(payload, dict) else None
    edges = payload.get("edges") if isinstance(payload, dict) else None

    if not isinstance(nodes, list):
        return [{"code": "INVALID_NODES", "message": "nodes must be a list"}]
    if not isinstance(edges, list):
        return [{"code": "INVALID_EDGES", "message": "edges must be a list"}]

    node_ids: set[str] = set()
    node_degree: dict[str, int] = {}

    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            issues.append({"code": "INVALID_NODE", "message": f"nodes[{index}] must be an object"})
            continue

        node_id = str(node.get("id") or "").strip()
        node_type = str(node.get("type") or "").strip()
        label = str(node.get("label") or "").strip()

        if not node_id:
            issues.append({"code": "MISSING_NODE_ID", "message": f"nodes[{index}] is missing id"})
            continue

        if node_id in node_ids:
            issues.append({"code": "DUPLICATE_NODE_ID", "message": f"Duplicate node id: {node_id}"})
        node_ids.add(node_id)
        node_degree.setdefault(node_id, 0)

        if not node_type:
            issues.append({"code": "MISSING_NODE_TYPE", "message": f"Node {node_id} is missing type"})
        elif node_type not in KNOWN_NODE_TYPES:
            issues.append({"code": "UNKNOWN_NODE_TYPE", "message": f"Node {node_id} has unknown type: {node_type}"})

        if not label:
            issues.append({"code": "MISSING_NODE_LABEL", "message": f"Node {node_id} is missing label"})

        attrs = node.get("attrs")
        if attrs is None:
            issues.append({"code": "MISSING_NODE_ATTRS", "message": f"Node {node_id} is missing attrs"})
        elif not isinstance(attrs, dict):
            issues.append({"code": "INVALID_NODE_ATTRS", "message": f"Node {node_id} attrs must be an object"})

    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            issues.append({"code": "INVALID_EDGE", "message": f"edges[{index}] must be an object"})
            continue

        source = str(edge.get("source") or "").strip()
        target = str(edge.get("target") or "").strip()
        edge_type = str(edge.get("type") or "").strip()

        if not source:
            issues.append({"code": "MISSING_EDGE_SOURCE", "message": f"edges[{index}] is missing source"})
        if not target:
            issues.append({"code": "MISSING_EDGE_TARGET", "message": f"edges[{index}] is missing target"})
        if not edge_type:
            issues.append({"code": "MISSING_EDGE_TYPE", "message": f"edges[{index}] is missing type"})
        elif edge_type not in KNOWN_EDGE_TYPES:
            issues.append({"code": "UNKNOWN_EDGE_TYPE", "message": f"Edge {index} has unknown type: {edge_type}"})

        if source and source not in node_ids:
            issues.append({"code": "EDGE_SOURCE_NOT_FOUND", "message": f"Edge source not found: {source}"})
        if target and target not in node_ids:
            issues.append({"code": "EDGE_TARGET_NOT_FOUND", "message": f"Edge target not found: {target}"})

        if source in node_degree:
            node_degree[source] += 1
        if target in node_degree:
            node_degree[target] += 1

    for node_id, degree in sorted(node_degree.items()):
        if degree == 0:
            issues.append({"code": "ISOLATED_NODE", "message": f"Node is isolated: {node_id}"})

    return issues


def _validate(run_root: Path, *, graph_rel_path: str, rebuild: bool) -> tuple[Path, list[dict[str, str]]]:
    graph_path = run_root / graph_rel_path

    if rebuild or not graph_path.exists():
        builder = _load_builder()
        builder.main([str(run_root), "--output", graph_rel_path])

    if not graph_path.exists():
        return graph_path, [{"code": "MISSING_GRAPH", "message": f"Missing graph file: {graph_path}"}]

    payload = _read_json(graph_path, {})
    if not isinstance(payload, dict):
        return graph_path, [{"code": "INVALID_GRAPH", "message": "Graph payload must be an object"}]

    issues = _validate_graph_payload(payload)
    return graph_path, issues


def _print_text(graph_path: Path, issues: list[dict[str, str]]) -> None:
    if not issues:
        print(f"OK: graph validation passed ({graph_path})")
        return

    print(f"Issues found: {len(issues)} graph issue(s)")
    for issue in issues:
        print(f"- [{issue['code']}] {issue['message']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate graph artifacts for one run directory")
    parser.add_argument("run_root", help="Path to artifacts/<run-id>/")
    parser.add_argument("--graph", default="graph/_graph.json", help="Graph path relative to run root")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild graph before validation")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    args = parser.parse_args(argv)

    run_root = Path(args.run_root).expanduser().resolve()
    if not run_root.exists():
        print(f"Run directory not found: {run_root}")
        return 1

    graph_path, issues = _validate(run_root, graph_rel_path=args.graph, rebuild=args.rebuild)

    if args.format == "json":
        print(
            json.dumps(
                {
                    "status": "failed" if issues else "ok",
                    "graphPath": str(graph_path),
                    "issueCount": len(issues),
                    "issues": issues,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )
    else:
        _print_text(graph_path, issues)

    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
