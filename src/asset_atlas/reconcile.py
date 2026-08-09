"""Reconcile manifest dispositions and preview evidence before publication."""
from __future__ import annotations
import json
import struct
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))

def _png_1024(path: Path) -> bool:
    try:
        header = path.read_bytes()[:24]
        return header[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", header[16:24]) == (1024, 1024)
    except (OSError, struct.error):
        return False

def reconcile(index_path: Path, output_root: Path) -> tuple[Path, bool]:
    """Validate final dispositions and write final_reconciliation.json."""
    index = _load(index_path)
    records, issues, malformed = index["records"], [], []
    counts = Counter(row["result"] for row in records)
    if sum(counts.values()) != len(records) or counts["PENDING"]:
        issues.append("FINAL_DISPOSITION_COUNTS_FAILED")
    ids = [row["atlas_asset_id"] for row in records]
    if len(ids) != len(set(ids)):
        issues.append("DUPLICATE_ASSET_ID")
    previews = [row["preview_path"] for row in records if row["result"] == "SUCCESS"]
    if len(previews) != len(set(previews)):
        issues.append("DUPLICATE_ACCEPTED_PREVIEW_PATH")
    for row in records:
        if row["result"] == "SUCCESS":
            if not row.get("preview_path") or not _png_1024(output_root / row["preview_path"]):
                malformed.append({"asset_id": row["atlas_asset_id"], "reason": "MISSING_OR_INVALID_1024_PNG"})
        elif row["result"] == "FAILED" and not row.get("failure_reason"):
            issues.append(f"FAILURE_WITHOUT_EVIDENCE:{row['atlas_asset_id']}")
        elif row["result"] == "EXCLUDED" and not row.get("exclusion_reason"):
            issues.append(f"EXCLUSION_WITHOUT_EVIDENCE:{row['atlas_asset_id']}")
    if malformed:
        issues.append(f"MALFORMED_ACCEPTED_PREVIEWS_{len(malformed)}")
    payload = {"schema": "blender_asset_atlas.final_reconciliation",
               "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "passed": not issues, "counts": dict(counts),
               "accepted_preview_count": len(previews), "malformed_previews": malformed, "issues": issues}
    path = output_root / "reports" / "final_reconciliation.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path, payload["passed"]

def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m asset_atlas.reconcile INDEX_JSON OUTPUT_ROOT")
    path, passed = reconcile(Path(sys.argv[1]), Path(sys.argv[2]))
    print(path)
    raise SystemExit(0 if passed else 2)

if __name__ == "__main__":
    main()

