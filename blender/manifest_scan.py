"""Read-only Blender datablock manifest scanner.

Run:
  blender --background --factory-startup --python blender/manifest_scan.py -- request.json result.json
"""
import json
import os
import sys
import time
import traceback
import bpy

ID_TYPES = ["objects", "collections", "materials", "node_groups", "worlds", "brushes",
            "images", "meshes", "actions", "armatures", "textures", "scenes", "texts"]

def scan_one(path):
    entry = {"path": path, "exists": os.path.isfile(path), "inspection_status": "PENDING",
             "inspection_error": None, "size_bytes": None, "mtime": None,
             "all_datablocks": {}, "asset_datablocks": {}, "all_counts": {}, "asset_counts": {},
             "elapsed_seconds": None}
    if not entry["exists"]:
        entry["inspection_status"] = "UNAVAILABLE_PATH_MISSING"
        return entry
    stat = os.stat(path)
    entry["size_bytes"] = stat.st_size
    entry["mtime"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime))
    started = time.time()
    try:
        with bpy.data.libraries.load(path, link=True, assets_only=False) as (source, _destination):
            for kind in ID_TYPES:
                names = sorted(getattr(source, kind, []) or [])
                if names:
                    entry["all_datablocks"][kind] = names
                    entry["all_counts"][kind] = len(names)
    except Exception as exc:
        entry["inspection_status"] = "FAILED_MANIFEST"
        entry["inspection_error"] = f"{type(exc).__name__}: {exc}"
        entry["elapsed_seconds"] = round(time.time() - started, 2)
        return entry
    try:
        with bpy.data.libraries.load(path, link=True, assets_only=True) as (source, _destination):
            for kind in ID_TYPES:
                names = sorted(getattr(source, kind, []) or [])
                if names:
                    entry["asset_datablocks"][kind] = names
                    entry["asset_counts"][kind] = len(names)
        entry["inspection_status"] = "OK"
    except Exception as exc:
        entry["inspection_status"] = "PARTIAL_ASSETS_ONLY_FAILED"
        entry["inspection_error"] = f"{type(exc).__name__}: {exc}"
    entry["elapsed_seconds"] = round(time.time() - started, 2)
    return entry

def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    request_path, result_path = args
    request = json.loads(open(request_path, encoding="utf-8-sig").read())
    result = {"tool": "manifest_scan", "tool_version": "1.0.0", "blender_version": bpy.app.version_string,
              "inspection_level": "L1_MANIFEST", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "files": []}
    for path in request["paths"]:
        print("SCAN_BEGIN", path, flush=True)
        try:
            result["files"].append(scan_one(path))
        except Exception:
            result["files"].append({"path": path, "inspection_status": "FAILED_UNEXPECTED",
                                    "inspection_error": traceback.format_exc(limit=3)})
        print("SCAN_END", path, flush=True)
    result["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(result_path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, ensure_ascii=False)
    print("MANIFEST_SCAN_OK", result_path, flush=True)

if __name__ == "__main__":
    main()

