"""Config-driven, read-only source discovery and manifest construction."""
from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from .identity import asset_id

TYPE_MAP = {"objects": "object", "collections": "collection", "materials": "material",
            "brushes": "brush", "node_groups": "node_group", "worlds": "world"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".webp", ".bmp", ".exr"}


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _files(root: Path, extensions: set[str]) -> list[Path]:
    return sorted((path for path in root.rglob("*") if path.is_file()
                   and path.suffix.casefold() in extensions
                   and not any(part.casefold() in {"backups", "_work"} for part in path.parts)),
                  key=lambda path: str(path).casefold())


def _snapshot(paths: list[Path]) -> dict[str, Any]:
    rows = []
    for path in paths:
        try:
            stat = path.stat()
            rows.append({"path": str(path), "size_bytes": stat.st_size, "mtime_ns": str(stat.st_mtime_ns)})
        except OSError as exc:
            rows.append({"path": str(path), "error": str(exc)})
    return {"file_count": len(rows), "files": rows}


def prepare(config_path: Path, work_dir: Path) -> Path:
    """Enumerate inputs and write source-scoped Blender manifest-scan requests."""
    config = _load(config_path)
    sources = config.get("sources", [])
    ids = [source.get("id") for source in sources]
    if not sources or not all(ids) or len(set(ids)) != len(ids):
        raise ValueError("config requires unique non-empty source ids")
    plan_sources: dict[str, Any] = {}
    for source in sources:
        source_id, root, mode = source["id"], Path(source["root"]), source.get("mode", "blend-directory")
        if mode == "single-blend":
            blends, images = [root], []
        elif mode == "image-directory":
            blends, images = [], _files(root, IMAGE_EXTENSIONS)
        elif mode == "blend-directory":
            blends, images = _files(root, {".blend"}), []
        else:
            raise ValueError(f"unsupported source mode: {mode}")
        plan_sources[source_id] = {
            "root": str(root), "profile": source.get("profile", "UNSPECIFIED"),
            "asset_browser": bool(source.get("asset_browser")), "mode": mode,
            "blend_paths": [str(path) for path in blends], "image_paths": [str(path) for path in images],
            "snapshot_before": _snapshot(blends + images),
        }
        if blends:
            _write(work_dir / f"manifest_{source_id}_request.json", {"paths": [str(path) for path in blends]})
    plan_path = work_dir / "discovery_plan.json"
    _write(plan_path, {"schema": "blender_asset_atlas.discovery_plan", "generated_utc": _utc(),
                       "source_order": ids, "sources": plan_sources})
    return plan_path


def _planned_preview(asset_kind: str) -> tuple[str, str]:
    if asset_kind in {"object", "collection"}:
        return "OBJECT_OR_COLLECTION", "EEVEE_EVALUATED_FULL_COLOR"
    if asset_kind == "material":
        return "MATERIAL_SPHERE", "EEVEE_MATERIAL_SPHERE"
    if asset_kind == "image_decal":
        return "IMAGE_DECAL", "SOURCE_IMAGE_SPLIT_BACKDROP"
    return "UNSUPPORTED", "UNSUPPORTED_EXPLICIT_FAILURE"


def _record(source_id: str, source: dict[str, Any], absolute: str, relative: str,
            attribute: str, name: str, kind: str, warnings: list[str]) -> dict[str, Any]:
    identity = asset_id(source_id, relative, kind, attribute, name)
    render_kind, preview_method = _planned_preview(kind)
    return {**identity, "asset_display_name": name, "asset_kind": kind,
            "logical_source_id": source_id, "source_profile": source["profile"],
            "source_relative_path": relative.replace("\\", "/"), "source_path": absolute,
            "internal_datablock_type": attribute, "internal_datablock_name": name,
            "render_kind": render_kind, "planned_preview_method": preview_method,
            "warnings": warnings}


def build(config_path: Path, work_dir: Path) -> Path:
    """Construct a deterministic asset manifest from L1 scan result files."""
    del config_path  # The plan captures the needed configuration at preparation time.
    plan = _load(work_dir / "discovery_plan.json")
    records, omissions, duplicates, seen = [], [], [], set()
    for source_id in plan["source_order"]:
        source = plan["sources"][source_id]
        root = Path(source["root"])
        result_path = work_dir / f"manifest_{source_id}.json"
        scanned = {row["path"]: row for row in _load(result_path).get("files", [])} if result_path.exists() else {}
        for absolute in source["blend_paths"]:
            scan = scanned.get(absolute)
            if not scan or scan.get("inspection_status") != "OK":
                omissions.append({"source": source_id, "path": absolute, "reason": "MANIFEST_SCAN_UNAVAILABLE"})
                continue
            data = scan.get("asset_datablocks", {}) if source["asset_browser"] else {
                key: values for key, values in scan.get("all_datablocks", {}).items()
                if key in {"objects", "collections", "materials"}}
            for attribute, names in data.items():
                kind = TYPE_MAP.get(attribute)
                if not kind:
                    continue
                relative = os.path.relpath(absolute, root)
                for name in names:
                    record = _record(source_id, source, absolute, relative, attribute, name, kind,
                                     [] if source["asset_browser"] else ["W201_NOT_ASSET_BROWSER_MARKED"])
                    if record["atlas_asset_id"] in seen:
                        duplicates.append(record["atlas_asset_id"])
                    else:
                        seen.add(record["atlas_asset_id"]); records.append(record)
        for absolute in source["image_paths"]:
            records.append(_record(source_id, source, absolute, os.path.relpath(absolute, root), "",
                                   Path(absolute).stem, "image_decal", ["W201_NOT_ASSET_BROWSER_MARKED"]))
    records.sort(key=lambda row: (row["logical_source_id"], row["asset_kind"],
                                  row["source_relative_path"].casefold(), row["asset_display_name"].casefold()))
    manifest_path = work_dir / "asset_manifest.json"
    _write(manifest_path, {"schema": "blender_asset_atlas.asset_manifest", "generated_utc": _utc(),
                           "record_count": len(records), "records": records,
                           "discovery_omissions": omissions, "duplicate_identity_ids": duplicates,
                           "counts_by_kind": dict(Counter(row["asset_kind"] for row in records))})
    return manifest_path


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[1] not in {"prepare", "build"}:
        raise SystemExit("Usage: python -m asset_atlas.discovery prepare|build CONFIG WORK_DIR")
    command, config, work = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    output = prepare(config, work) if command == "prepare" else build(config, work)
    print(output)


if __name__ == "__main__":
    main()

