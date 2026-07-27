#!/usr/bin/env python3
"""Cross-platform confcli installation checker."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    candidates = [
        script_dir / ".venv" / "bin" / "confcli",
        script_dir / ".venv" / "Scripts" / "confcli.exe",
    ]

    executable = next((candidate for candidate in candidates if candidate.exists()), None)
    if executable is None:
        print(
            "confcli is not installed. Run bash .github/tools/confcli/setup.sh "
            "or powershell -ExecutionPolicy Bypass -File .github/tools/confcli/setup.ps1",
            file=sys.stderr,
        )
        return 1

    result = subprocess.run([str(executable), "--help"], check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())