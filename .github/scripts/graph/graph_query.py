#!/usr/bin/env python3
"""Query graph data produced by build_graph_model.py."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _index_nodes(graph: dict[str, Any]) -> dict[str, dict[str, Any]]:
    nodes = graph.get("nodes") if isinstance(graph, dict) else []
    indexed: dict[str, dict[str, Any]] = {}
    for node in nodes if isinstance(nodes, list) else []:
        if isinstance(node, dict) and node.get("id"):
            indexed[str(node["id"])] = node
    return indexed


def _edges(graph: dict[str, Any]) -> list[dict[str, Any]]:
    edges = graph.get("edges") if isinstance(graph, dict) else []
    return [item for item in edges if isinstance(item, dict)] if isinstance(edges, list) else []


def query_defect_impact(graph: dict[str, Any], defect_id: str) -> dict[str, Any]:
    nodes = _index_nodes(graph)
    edges = _edges(graph)

    defect_node_id = f"defect:{defect_id}"
    if defect_node_id not in nodes:
        return {
            "found": False,
            "defectId": defect_id,
            "impactedTcids": [],
            "impactedFeatures": [],
            "suggestedRegressionTcids": [],
        }

    execution_nodes: set[str] = {
        edge["source"]
        for edge in edges
        if edge.get("type") == "FAILS_WITH" and edge.get("target") == defect_node_id
    }

    impacted_tcids: set[str] = set()
    impacted_features: set[str] = set()

    for edge in edges:
        if edge.get("type") != "EXECUTED_AS":
            continue
        if edge.get("target") not in execution_nodes:
            continue
        tcid_node = str(edge.get("source") or "")
        if tcid_node.startswith("tcid:"):
            impacted_tcids.add(tcid_node.split(":", 1)[1])

    tcid_node_ids = {f"tcid:{tcid}" for tcid in impacted_tcids}
    for edge in edges:
        if edge.get("type") != "COVERS":
            continue
        if edge.get("target") not in tcid_node_ids:
            continue
        feature_node = str(edge.get("source") or "")
        if feature_node.startswith("feature:"):
            impacted_features.add(feature_node.split(":", 1)[1])

    return {
        "found": True,
        "defectId": defect_id,
        "impactedTcids": sorted(impacted_tcids),
        "impactedFeatures": sorted(impacted_features),
        "suggestedRegressionTcids": sorted(impacted_tcids),
    }


def query_feature_convergence(graph: dict[str, Any], feature_id: str, last_n: int) -> dict[str, Any]:
    nodes = _index_nodes(graph)
    edges = _edges(graph)

    feature_node_id = f"feature:{feature_id}"
    if feature_node_id not in nodes:
        return {
            "found": False,
            "featureId": feature_id,
            "tcids": [],
            "currentFailedTcids": [],
            "currentPassedTcids": [],
            "recentLoopTrend": [],
        }

    tcid_nodes = {
        edge["target"]
        for edge in edges
        if edge.get("type") == "COVERS" and edge.get("source") == feature_node_id
    }

    tcids: set[str] = set()
    failed_tcids: set[str] = set()
    passed_tcids: set[str] = set()

    execution_status_by_node: dict[str, str] = {}
    for node_id, node in nodes.items():
        if not node_id.startswith("execution:"):
            continue
        attrs = node.get("attrs") if isinstance(node.get("attrs"), dict) else {}
        execution_status_by_node[node_id] = str(attrs.get("status") or "Not Run")

    for edge in edges:
        if edge.get("type") != "EXECUTED_AS":
            continue
        tcid_node_id = str(edge.get("source") or "")
        execution_node_id = str(edge.get("target") or "")
        if tcid_node_id not in tcid_nodes:
            continue
        if tcid_node_id.startswith("tcid:"):
            tcid = tcid_node_id.split(":", 1)[1]
            tcids.add(tcid)
            status = execution_status_by_node.get(execution_node_id, "Not Run")
            if status == "Failed":
                failed_tcids.add(tcid)
            elif status == "Passed":
                passed_tcids.add(tcid)

    loop_nodes = [
        node
        for node in nodes.values()
        if node.get("type") == "loop_iteration"
    ]
    loop_nodes.sort(key=lambda node: int(str(node.get("id") or "loop:0").split(":", 1)[1] or 0))
    if last_n > 0:
        loop_nodes = loop_nodes[-last_n:]

    trend: list[dict[str, Any]] = []
    for node in loop_nodes:
        attrs = node.get("attrs") if isinstance(node.get("attrs"), dict) else {}
        objective = attrs.get("objective") if isinstance(attrs.get("objective"), dict) else {}
        trend.append(
            {
                "iteration": int(str(node.get("id") or "loop:0").split(":", 1)[1] or 0),
                "action": attrs.get("action"),
                "reason": attrs.get("reason"),
                "globalFailedTcids": objective.get("failedTcids"),
                "globalPassedTcids": objective.get("passedTcids"),
                "globalBlockedTcids": objective.get("blockedTcids"),
            }
        )

    return {
        "found": True,
        "featureId": feature_id,
        "tcids": sorted(tcids),
        "currentFailedTcids": sorted(failed_tcids),
        "currentPassedTcids": sorted(passed_tcids),
        "currentConverged": len(failed_tcids) == 0,
        "recentLoopTrend": trend,
    }


def query_high_risk(graph: dict[str, Any], top_k: int) -> dict[str, Any]:
    nodes = _index_nodes(graph)
    edges = _edges(graph)

    degree: dict[str, int] = {node_id: 0 for node_id in nodes.keys()}
    for edge in edges:
        source = str(edge.get("source") or "")
        target = str(edge.get("target") or "")
        if source in degree:
            degree[source] += 1
        if target in degree:
            degree[target] += 1

    execution_failed: set[str] = set()
    for node_id, node in nodes.items():
        if not node_id.startswith("execution:"):
            continue
        attrs = node.get("attrs") if isinstance(node.get("attrs"), dict) else {}
        if str(attrs.get("status") or "") == "Failed":
            execution_failed.add(node_id)

    candidate_ids: set[str] = set()
    for node_id in execution_failed:
        candidate_ids.add(node_id)
        for edge in edges:
            if edge.get("target") == node_id and str(edge.get("source") or "").startswith("tcid:"):
                candidate_ids.add(str(edge["source"]))
            if edge.get("source") == node_id and str(edge.get("target") or "").startswith("defect:"):
                candidate_ids.add(str(edge["target"]))

    ranked = sorted(candidate_ids, key=lambda node_id: (-degree.get(node_id, 0), node_id))
    if top_k > 0:
        ranked = ranked[:top_k]

    items: list[dict[str, Any]] = []
    for node_id in ranked:
        node = nodes.get(node_id, {})
        items.append(
            {
                "nodeId": node_id,
                "type": node.get("type"),
                "label": node.get("label"),
                "degree": degree.get(node_id, 0),
            }
        )

    return {
        "topK": top_k,
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Query graph produced by build_graph_model.py")
    parser.add_argument("graph_path", help="Path to graph json file")

    subparsers = parser.add_subparsers(dest="query", required=True)

    p_defect = subparsers.add_parser("defect-impact", help="Find impacted features/tcids for one defect")
    p_defect.add_argument("--defect-id", required=True, help="Defect ID, for example PROJ-123")

    p_feature = subparsers.add_parser("feature-convergence", help="Get convergence status for one feature")
    p_feature.add_argument("--feature-id", required=True, help="Feature ID")
    p_feature.add_argument("--last-n", type=int, default=5, help="Number of recent loop iterations to include")

    p_risk = subparsers.add_parser("high-risk", help="Rank high-risk nodes by degree around failed executions")
    p_risk.add_argument("--top-k", type=int, default=10, help="Top K nodes to return")

    args = parser.parse_args(argv)

    graph_path = Path(args.graph_path).expanduser().resolve()
    if not graph_path.exists():
        print(json.dumps({"status": "error", "message": f"Graph file not found: {graph_path}"}, ensure_ascii=False))
        return 1

    graph = _read_json(graph_path, {})
    if not isinstance(graph, dict):
        print(json.dumps({"status": "error", "message": "Invalid graph payload"}, ensure_ascii=False))
        return 1

    if args.query == "defect-impact":
        result = query_defect_impact(graph, defect_id=args.defect_id)
    elif args.query == "feature-convergence":
        result = query_feature_convergence(graph, feature_id=args.feature_id, last_n=max(0, args.last_n))
    elif args.query == "high-risk":
        result = query_high_risk(graph, top_k=max(0, args.top_k))
    else:
        print(json.dumps({"status": "error", "message": f"Unsupported query: {args.query}"}, ensure_ascii=False))
        return 1

    print(json.dumps({"status": "ok", "query": args.query, "result": result}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
