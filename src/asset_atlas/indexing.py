"""Build a searchable, privacy-safe index from an asset manifest and batch results."""
from __future__ import annotations
import csv
import json
import struct
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))

def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def _png_1024(path: Path) -> bool:
    try:
        header = path.read_bytes()[:24]
        return header[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", header[16:24]) == (1024, 1024)
    except (OSError, struct.error):
        return False

def _batch_records(batch_dir: Path) -> dict[str, dict[str, Any]]:
    actual: dict[str, dict[str, Any]] = {}
    for path in sorted(batch_dir.glob("*.json"), key=lambda item: item.stat().st_mtime):
        for record in _load(path).get("records", []):
            actual[record["atlas_asset_id"]] = record
    return actual

def build(manifest_path: Path, batch_dir: Path, output_root: Path) -> Path:
    """Write searchable index and explicit failure records."""
    manifest, actual = _load(manifest_path), _batch_records(batch_dir)
    rows, failures = [], []
    for item in manifest["records"]:
        got = actual.get(item["atlas_asset_id"], {})
        result = got.get("result", "PENDING")
        filename = got.get("output_file") if result == "SUCCESS" else None
        preview_path = f"previews/{item['logical_source_id']}/{filename}" if filename else None
        if result == "SUCCESS" and not _png_1024(output_root / preview_path):
            result, preview_path = "FAILED", None
            got = {**got, "failure_reason": "PREVIEW_VALIDATION_FAILED: missing or non-1024 PNG"}
        if result not in {"SUCCESS", "FAILED", "EXCLUDED", "PENDING"}:
            result = "FAILED"
            got = {**got, "failure_reason": f"UNKNOWN_RESULT_STATE: {got.get('result')!r}"}
        disposition = {"SUCCESS": "SUCCESSFUL_PREVIEW", "EXCLUDED": "INTENTIONAL_NONVISUAL_EXCLUSION",
                       "FAILED": "TECHNICAL_FAILURE", "PENDING": "PENDING"}[result]
        row = {
            "atlas_asset_id": item["atlas_asset_id"], "asset_name": item["asset_display_name"],
            "source": item["logical_source_id"], "asset_type": item["asset_kind"],
            "relative_source_path": item["source_relative_path"], "preview_path": preview_path,
            "preview_method": got.get("preview_method", item["planned_preview_method"]),
            "result": result, "final_disposition": disposition,
            "warnings": list(item.get("warnings") or []) + list(got.get("warnings") or []),
            "failure_status": result == "FAILED",
            "failure_reason": None if result in {"SUCCESS", "EXCLUDED"} else got.get("failure_reason"),
            "exclusion_reason": got.get("exclusion_reason") if result == "EXCLUDED" else None,
            "render_seconds": got.get("render_seconds"),
        }
        rows.append(row)
        if result == "FAILED":
            failures.append(row)
    counts = Counter(row["result"] for row in rows)
    reports = output_root / "reports"
    payload = {"schema": "blender_asset_atlas.index", "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "total_records": len(rows), "success_count": counts["SUCCESS"], "excluded_count": counts["EXCLUDED"],
               "failed_count": counts["FAILED"], "pending_count": counts["PENDING"], "records": rows}
    index_path = reports / "atlas_index.json"
    _write(index_path, payload)
    _write(reports / "failure_records.json", failures)
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "atlas_index.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = list(rows[0]) if rows else []
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "warnings": ";".join(row["warnings"])})
    return index_path

def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("Usage: python -m asset_atlas.indexing MANIFEST BATCH_RESULTS OUTPUT_ROOT")
    print(build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))

if __name__ == "__main__":
    main()

