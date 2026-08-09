import json
import tempfile
import unittest
from pathlib import Path

from asset_atlas.discovery import build as build_manifest
from asset_atlas.discovery import prepare
from asset_atlas.indexing import build as build_index
from asset_atlas.reconcile import reconcile


def png_header(width=1024, height=1024):
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * 8 + width.to_bytes(4, "big") + height.to_bytes(4, "big")


class PipelineTests(unittest.TestCase):
    def test_synthetic_discovery_index_and_reconciliation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            library = root / "library"
            library.mkdir()
            source = library / "synthetic.blend"
            source.touch()
            config = root / "config.json"
            config.write_text(json.dumps({"sources": [{"id": "synthetic", "root": str(library),
                "profile": "TEST", "asset_browser": True, "mode": "blend-directory"}]}))
            work = root / "work"
            prepare(config, work)
            (work / "manifest_synthetic.json").write_text(json.dumps({"files": [{
                "path": str(source), "inspection_status": "OK",
                "asset_datablocks": {"objects": ["Test Rock"]}}]}))
            manifest_path = build_manifest(config, work)
            manifest = json.loads(manifest_path.read_text())
            record = manifest["records"][0]
            output = root / "output"
            preview = output / "previews" / "synthetic" / "test.png"
            preview.parent.mkdir(parents=True)
            preview.write_bytes(png_header())
            batches = root / "batches"
            batches.mkdir()
            (batches / "batch.json").write_text(json.dumps({"records": [{
                "atlas_asset_id": record["atlas_asset_id"], "result": "SUCCESS",
                "output_file": "test.png", "render_seconds": 0.1}]}))
            index_path = build_index(manifest_path, batches, output)
            _path, passed = reconcile(index_path, output)
            self.assertTrue(passed)

