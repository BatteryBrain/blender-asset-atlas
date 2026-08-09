import unittest

from asset_atlas.identity import IdentityPathError, asset_id, normalize_relative_path


class IdentityTests(unittest.TestCase):
    def test_stable_across_path_separators_and_source_case(self):
        first = asset_id("Library", r"Models\Stone.blend", "Object", "objects", "Rock")
        second = asset_id("library", "models/stone.blend", "object", "objects", "Rock")
        self.assertEqual(first["atlas_asset_id"], second["atlas_asset_id"])

    def test_rejects_absolute_and_traversal_paths(self):
        with self.assertRaises(IdentityPathError):
            normalize_relative_path("C:/asset-library/file.blend")
        with self.assertRaises(IdentityPathError):
            normalize_relative_path("../file.blend")

