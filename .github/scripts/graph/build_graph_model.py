#!/usr/bin/env python3
"""Build a deterministic graph model from one QA run directory.

Graph nodes include:
- feature, tcid, execution, defect, report, loop_iteration

Graph edges include:
- COVERS (feature -> tcid)
- EXECUTED_AS (tcid -> execution)
- FAILS_WITH (execution -> defect)
- INCLUDED_IN_REPORT (feature -> report)
- NEXT_ITERATION (loop_iteration -> loop_iteration)
- ITERATION_SNAPSHOT (loop_iteration -> execution)
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _as_list(value: Any) -> list[Any]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    return [value]


def _source_refs(feature: dict[str, Any]) -> list[str]:
    refs: list[str] = []
    for item in _as_list(feature.get("sourceRefs")):
        if isinstance(item, dict):
            for key in ("key", "url", "id", "pageId", "section", "field"):
                if item.get(key):
                    refs.append(str(item[key]).strip())
                    break
            else:
                refs.append(json.dumps(item, ensure_ascii=False, sort_keys=True))
        else:
            text = str(item).strip()
            if text:
                refs.append(text)
    return list(dict.fromkeys(refs))


def _normalize_status(value: str) -> str:
    text = (value or "").strip()
    return text if text else "Not Run"


def _load_features(run_root: Path) -> dict[str, dict[str, Any]]:
    payload = _read_json(run_root / "requirements" / "_feature_list.json", {})
    features = payload.get("features") if isinstance(payload, dict) else []
    result: dict[str, dict[str, Any]] = {}
    for feature in _as_list(features):
        if not isinstance(feature, dict):
            continue
        feature_id = str(feature.get("id") or "").strip()
        if feature_id:
            result[feature_id] = feature
    return result


def _load_cases(run_root: Path) -> list[dict[str, str]]:
    return _read_csv_rows(run_root / "test-cases" / "_index.csv")


def _load_execution_by_tcid(run_root: Path) -> dict[str, dict[str, str]]:
    execution_root = run_root / "execution"
    mapping: dict[str, dict[str, str]] = {}
    if not execution_root.exists():
        return mapping
    for csv_path in sorted(execution_root.rglob("*.csv")):
        for row in _read_csv_rows(csv_path):
            tcid = (row.get("TCID") or "").strip()
            if tcid:
                mapping[tcid] = row
    return mapping


def _load_defects_by_tcid(run_root: Path) -> dict[str, str]:
    payload = _read_json(run_root / "defects" / "_index.json", {})
    defects = payload.get("defects") if isinstance(payload, dict) else []

    mapping: dict[str, str] = {}
    for defect in _as_list(defects):
        if not isinstance(defect, dict):
            continue
        defect_id = str(defect.get("jiraKey") or defect.get("id") or "").strip()
        if not defect_id:
            continue
        tcids = _as_list(defect.get("affectedTCIDs") or defect.get("relatedTCIDs"))
        for tcid in tcids:
            tcid_text = str(tcid).strip()
            if tcid_text:
                mapping[tcid_text] = defect_id
    return mapping


def _load_report(run_root: Path) -> tuple[str, str]:
    payload = _read_json(run_root / "reports" / "_manifest.json", {})
    if not isinstance(payload, dict):
        return "report:default", "Traceability Coverage"

    traceability = payload.get("traceability") if isinstance(payload.get("traceability"), dict) else {}
    report_section = str(traceability.get("reportSection") or "Traceability Coverage")
    report_id = str(payload.get("reportId") or payload.get("id") or "default")
    return f"report:{report_id}", report_section


def _load_loop_history(run_root: Path) -> list[dict[str, Any]]:
    payload = _read_json(run_root / "loop" / "_history.json", [])
    if not isinstance(payload, list):
        return []
    return [item for item in payload if isinstance(item, dict)]


def _node(node_id: str, node_type: str, label: str, attrs: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": node_id,
        "type": node_type,
        "label": label,
        "attrs": attrs,
    }


def _edge(source: str, target: str, edge_type: str, attrs: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "source": source,
        "target": target,
        "type": edge_type,
        "attrs": attrs or {},
    }


def build_graph(run_root: Path) -> dict[str, Any]:
    features = _load_features(run_root)
    cases = _load_cases(run_root)
    execution_by_tcid = _load_execution_by_tcid(run_root)
    defects_by_tcid = _load_defects_by_tcid(run_root)
    report_node_id, report_section = _load_report(run_root)
    loop_history = _load_loop_history(run_root)

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    node_ids: set[str] = set()

    def add_node(node_id: str, node_type: str, label: str, attrs: dict[str, Any]) -> None:
        if node_id in node_ids:
            return
        node_ids.add(node_id)
        nodes.append(_node(node_id, node_type, label, attrs))

    add_node(report_node_id, "report", report_section, {"section": report_section})

    cases_by_feature: dict[str, list[dict[str, str]]] = {}
    for case in cases:
        feature_id = (case.get("Feature ID") or case.get("Linked Requirement") or "").strip()
        if feature_id:
            cases_by_feature.setdefault(feature_id, []).append(case)

    execution_nodes: list[str] = []

    for feature_id, feature in sorted(features.items()):
        feature_node_id = f"feature:{feature_id}"
        add_node(
            feature_node_id,
            "feature",
            feature_id,
            {
                "sourceRefs": _source_refs(feature),
            },
        )
        edges.append(_edge(feature_node_id, report_node_id, "INCLUDED_IN_REPORT", {}))

        for case in sorted(cases_by_feature.get(feature_id, []), key=lambda row: (row.get("TCID") or "")):
            tcid = (case.get("TCID") or "").strip()
            if not tcid:
                continue
            tcid_node_id = f"tcid:{tcid}"
            add_node(
                tcid_node_id,
                "tcid",
                tcid,
                {
                    "featureId": feature_id,
                    "testType": (case.get("Test Type") or "").strip(),
                    "priority": (case.get("Priority") or "").strip(),
                },
            )
            edges.append(_edge(feature_node_id, tcid_node_id, "COVERS", {}))

            execution = execution_by_tcid.get(tcid, {})
            status = _normalize_status(execution.get("Status") if isinstance(execution, dict) else "")
            execution_node_id = f"execution:{tcid}"
            add_node(
                execution_node_id,
                "execution",
                f"{tcid}:{status}",
                {
                    "tcid": tcid,
                    "status": status,
                    "evidence": (execution.get("Evidence") or "").strip() if isinstance(execution, dict) else "",
                },
            )
            execution_nodes.append(execution_node_id)
            edges.append(_edge(tcid_node_id, execution_node_id, "EXECUTED_AS", {"status": status}))

            defect_id = ""
            if isinstance(execution, dict):
                defect_id = str(execution.get("Defect ID") or "").strip()
            if not defect_id:
                defect_id = defects_by_tcid.get(tcid, "")

            if defect_id and status == "Failed":
                defect_node_id = f"defect:{defect_id}"
                add_node(defect_node_id, "defect", defect_id, {"defectId": defect_id})
                edges.append(_edge(execution_node_id, defect_node_id, "FAILS_WITH", {}))

    previous_iteration_node_id: str | None = None
    for item in sorted(loop_history, key=lambda row: int(row.get("cycle") or 0)):
        cycle = int(item.get("cycle") or 0)
        if cycle <= 0:
            continue
        loop_node_id = f"loop:{cycle}"
        add_node(
            loop_node_id,
            "loop_iteration",
            f"Iteration {cycle}",
            {
                "action": str(item.get("action") or ""),
                "reason": str(item.get("reason") or ""),
                "remainingBudget": item.get("remainingBudget"),
                "objective": item.get("objective") if isinstance(item.get("objective"), dict) else {},
            },
        )

        if previous_iteration_node_id is not None:
            edges.append(_edge(previous_iteration_node_id, loop_node_id, "NEXT_ITERATION", {}))

        for execution_node_id in sorted(set(execution_nodes)):
            edges.append(_edge(loop_node_id, execution_node_id, "ITERATION_SNAPSHOT", {}))

        previous_iteration_node_id = loop_node_id

    nodes.sort(key=lambda item: item["id"])
    edges.sort(key=lambda item: (item["source"], item["type"], item["target"]))

    return {
        "generatedAt": _utc_now(),
        "runRoot": str(run_root),
        "schemaVersion": "1.0.0",
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "nodeCount": len(nodes),
            "edgeCount": len(edges),
            "nodeTypes": {
                "feature": sum(1 for item in nodes if item["type"] == "feature"),
                "tcid": sum(1 for item in nodes if item["type"] == "tcid"),
                "execution": sum(1 for item in nodes if item["type"] == "execution"),
                "defect": sum(1 for item in nodes if item["type"] == "defect"),
                "report": sum(1 for item in nodes if item["type"] == "report"),
                "loop_iteration": sum(1 for item in nodes if item["type"] == "loop_iteration"),
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build graph model for one QA run directory")
    parser.add_argument("run_root", help="Path to artifacts/<run-id>/")
    parser.add_argument(
        "--output",
        default="graph/_graph.json",
        help="Output path relative to run root (default: graph/_graph.json)",
    )
    args = parser.parse_args(argv)

    run_root = Path(args.run_root).expanduser().resolve()
    if not run_root.exists():
        print(json.dumps({"status": "error", "message": f"Run directory not found: {run_root}"}, ensure_ascii=False))
        return 1

    graph = build_graph(run_root)
    output_path = run_root / args.output
    _write_json(output_path, graph)

    print(
        json.dumps(
            {
                "status": "ok",
                "graphPath": str(output_path),
                "nodeCount": graph["stats"]["nodeCount"],
                "edgeCount": graph["stats"]["edgeCount"],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
