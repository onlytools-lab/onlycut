import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from prepare_release_assets import prepare

UPGRADE = "{6E02C1AA-9A9D-4CB1-8F6F-37AD338F316A}"
PROPERTY = "ONLYCUT_SAME_VERSION_FOUND"
CONDITION = "Installed OR NOT ONLYCUT_SAME_VERSION_FOUND"
COMMIT = "a" * 40
VERSION = "1.0.2"


class PrepareReleaseAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "candidate"
        self.source.mkdir()
        self.payload = b"MSI candidate fixture; not a real installer"
        digest = hashlib.sha256(self.payload).hexdigest()
        (self.source / "CutPic-Setup-x64.msi").write_bytes(self.payload)
        manifest = {
            "product": "OnlyCut",
            "version": VERSION,
            "commit": COMMIT,
            "dirty": False,
            "productCode": "candidate-product-code",
            "upgradeCode": UPGRADE,
            "assets": [{
                "name": "CutPic-Setup-x64.msi",
                "size": len(self.payload),
                "sha256": digest
            }]
        }
        metadata = {
            "Properties": {
                "ProductVersion": VERSION,
                "ProductName": "CutPic",
                "ProductCode": "candidate-product-code",
                "UpgradeCode": UPGRADE,
                "SecureCustomProperties": PROPERTY
            },
            "Components": [["component"]],
            "Upgrades": [[UPGRADE, VERSION, VERSION, "770", PROPERTY]],
            "LaunchConditions": [[CONDITION, "message"]],
            "ExecuteSequence": [["FindRelatedProducts", "", 25], ["LaunchConditions", "", 100]],
            "UISequence": [["FindRelatedProducts", "", 25], ["LaunchConditions", "", 100]],
            "SummaryTemplate": "x64;2052"
        }
        (self.source / "candidate-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (self.source / "msi-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        (self.source / "SHA256SUMS.txt").write_text(
            f"{digest}  CutPic-Setup-x64.msi", encoding="utf-8"
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_stages_exact_canonical_assets_and_preserves_source(self):
        output = prepare(self.source, self.root / "release-assets", VERSION, COMMIT)
        expected = {
            "onlycut-setup-v1.0.2-windows-x64.msi",
            "onlycut-manifest-v1.0.2-windows-x64.json",
            "onlycut-checksums-v1.0.2-windows-x64.txt"
        }
        self.assertEqual({p.name for p in output.iterdir()}, expected)
        self.assertEqual(
            {p.name for p in self.source.iterdir()},
            {"CutPic-Setup-x64.msi", "candidate-manifest.json", "msi-metadata.json", "SHA256SUMS.txt"}
        )
        manifest = json.loads((output / "onlycut-manifest-v1.0.2-windows-x64.json").read_text())
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertEqual(manifest["checksums"], "onlycut-checksums-v1.0.2-windows-x64.txt")
        self.assertEqual(manifest["assets"][0]["name"], "onlycut-setup-v1.0.2-windows-x64.msi")
        self.assertEqual(manifest["assets"][0]["size"], len(self.payload))
        self.assertEqual(manifest["assets"][0]["sha256"], hashlib.sha256(self.payload).hexdigest())
        self.assertEqual(
            (output / manifest["checksums"]).read_text(),
            f"{manifest['assets'][0]['sha256']}  {manifest['assets'][0]['name']}\n"
        )

    def test_rejects_nonempty_output_directory_without_overwriting(self):
        output = self.root / "release-assets"
        output.mkdir()
        sentinel = output / "keep.txt"
        sentinel.write_text("do not overwrite")
        with self.assertRaises(ValueError):
            prepare(self.source, output, VERSION, COMMIT)
        self.assertEqual(sentinel.read_text(), "do not overwrite")

    def test_rejects_dirty_candidate(self):
        manifest_path = self.source / "candidate-manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["dirty"] = True
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            prepare(self.source, self.root / "release-assets", VERSION, COMMIT)

    def test_rejects_tampered_candidate_msi(self):
        (self.source / "CutPic-Setup-x64.msi").write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            prepare(self.source, self.root / "release-assets", VERSION, COMMIT)

    def test_rejects_version_or_commit_not_bound_to_candidate(self):
        with self.assertRaises(ValueError):
            prepare(self.source, self.root / "release-assets", "1.0.1", COMMIT)
        with self.assertRaises(ValueError):
            prepare(self.source, self.root / "release-assets", VERSION, "b" * 40)


if __name__ == "__main__":
    unittest.main(verbosity=2)
