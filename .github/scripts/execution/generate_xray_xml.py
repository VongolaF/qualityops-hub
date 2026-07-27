#!/usr/bin/env python3
"""
Generate Xray-compatible JUnit XML from execution result CSV for import into Test Execution.

Usage:
  python3 generate_xray_xml.py <execution_result.csv> [--output output.xml]
  python3 generate_xray_xml.py <execution_result.csv> --json [--output output.json]

Input: CSV with columns: TCID, Test Summary, Status, Priority, Actual Result, Evidence
Output: JUnit XML (Xray-compatible) or Xray JSON import format

Status mapping policy:
    Passed  -> PASS
    Failed  -> FAIL
    Blocked -> ABORTED
    Not Run / Skipped -> N/A
"""

import csv
import json
import sys
import os
from datetime import datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom


def read_csv(filepath):
    cases = []
    with open(filepath, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cases.append(row)
    return cases


def status_to_xray(status):
    mapping = {
        "Passed": "PASS",
        "Failed": "FAIL",
        "Blocked": "ABORTED",
        "Not Run": "N/A",
        "Skipped": "N/A",
        "N/A": "N/A",
    }
    return mapping.get(status, "N/A")


def generate_junit_xml(cases, suite_name="Test Execution"):
    testsuite = Element("testsuite", {
        "name": suite_name,
        "tests": str(len(cases)),
        "failures": str(sum(1 for c in cases if c.get("Status") == "Failed")),
        "errors": "0",
        "skipped": str(sum(1 for c in cases if c.get("Status") in ("Blocked", "Not Run", "Skipped"))),
        "timestamp": datetime.now().isoformat(),
    })

    for case in cases:
        tcid = case.get("TCID", "unknown").strip()
        title = case.get("Test Summary", "").strip()
        status = case.get("Status", "Not Run").strip()
        actual = case.get("Actual Result", "").strip()

        testcase = SubElement(testsuite, "testcase", {
            "classname": suite_name,
            "name": f"[{tcid}] {title}" if title else tcid,
        })

        if status == "Failed":
            failure = SubElement(testcase, "failure", {
                "message": title or tcid,
                "type": "AssertionError",
            })
            failure.text = actual
        elif status == "Blocked":
            skipped = SubElement(testcase, "skipped", {
                "message": actual or "Blocked due to missing prerequisites",
            })
        elif status in ("Not Run", "Skipped"):
            skipped = SubElement(testcase, "skipped", {
                "message": "Not executed in this run",
            })

    xml_str = minidom.parseString(tostring(testsuite, "utf-8")).toprettyxml(indent="  ")
    return xml_str


def generate_xray_json(cases, execution_key=None):
    test_results = []
    for case in cases:
        tcid = case.get("TCID", "").strip()
        status = case.get("Status", "Not Run").strip()
        actual = case.get("Actual Result", "").strip()

        result = {
            "testKey": tcid,
            "status": status_to_xray(status),
        }
        if status == "Failed" and actual:
            result["comment"] = actual
        test_results.append(result)

    payload = {
        "info": {
            "summary": f"Execution result sync — {datetime.now().isoformat()}",
        },
        "tests": test_results,
    }
    if execution_key:
        payload["testExecutionKey"] = execution_key

    return json.dumps(payload, indent=2, ensure_ascii=False)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    filepath = sys.argv[1]
    output_path = None
    use_json = False

    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--output" and i + 1 < len(args):
            output_path = args[i + 1]
            i += 2
        elif args[i] == "--json":
            use_json = True
            i += 1
        else:
            i += 1

    if not os.path.exists(filepath):
        print(f"Error: file not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    cases = read_csv(filepath)

    if use_json:
        output = generate_xray_json(cases)
        default_name = "xray_import.json"
    else:
        output = generate_junit_xml(cases)
        default_name = "xray_import.xml"

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"Written to {output_path}")
    else:
        print(output)

    print(f"Processed {len(cases)} test cases", file=sys.stderr)


if __name__ == "__main__":
    main()
