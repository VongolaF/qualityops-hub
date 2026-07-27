from __future__ import annotations

import csv
import io
import sys
from pathlib import Path


def normalize_csv(path: Path) -> None:
    raw = path.read_bytes()

    text = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        raise UnicodeDecodeError("csv", raw, 0, 1, "Unable to decode CSV with supported encodings")

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    rows = list(csv.reader(io.StringIO(text, newline="")))

    normalized_rows = []
    for row in rows:
        normalized_row = []
        for cell in row:
            normalized_cell = (
                cell.replace("\\r\\n", "\n")
                .replace("\\n", "\n")
                .replace("\\r", "\n")
            )
            normalized_row.append(normalized_cell)
        normalized_rows.append(normalized_row)

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\r\n")
        writer.writerows(normalized_rows)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python normalize_csv_for_excel.py <csv_path>")
        raise SystemExit(1)

    csv_path = Path(sys.argv[1]).expanduser().resolve()
    if not csv_path.exists():
        print(f"File not found: {csv_path}")
        raise SystemExit(1)

    normalize_csv(csv_path)
    print(f"Normalized for Excel: {csv_path}")
