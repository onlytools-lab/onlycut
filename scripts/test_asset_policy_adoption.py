import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import ods

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "onlytools.config.json"
VERSION = "1.0.2"


class OnlyCutAssetPolicyAdoptionTests(unittest.TestCase):
    def test_product_config_explicitly_adopts_policy_without_breaking_legacy_field(self):
        self.assertEqual(ods.config(str(CONFIG)), 0)
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        release = config["release"]
        self.assertIsInstance(release["assetNaming"], str)
        self.assertEqual(release["assetNaming"], "CutPic-Setup-x64.msi")
        policy = release["assetNamingPolicy"]
        self.assertEqual(policy["policyVersion"], 1)
        self.assertTrue(policy["versionRequired"])
        self.assertEqual(policy["platform"], "windows")
        self.assertEqual(policy["architecture"], "x64")
        self.assertFalse(policy["allowPrerelease"])
        self.assertEqual(policy["allowedTypes"]["setup"]["allowedExtensionSets"], [["msi"]])
        self.assertEqual(policy["allowedTypes"]["setup"]["required"], True)
        self.assertTrue(policy["allowedTypes"]["manifest"]["requiredWhenPayloadExists"])
        self.assertTrue(policy["allowedTypes"]["checksums"]["requiredWhenPayloadExists"])

    def test_actual_product_config_accepts_canonical_manifest_and_checksums(self):
        payload = b"OnlyCut MSI fixture bytes"
        digest = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            assets = Path(directory)
            payload_name = f"onlycut-setup-v{VERSION}-windows-x64.msi"
            checksums_name = f"onlycut-checksums-v{VERSION}-windows-x64.txt"
            manifest_name = f"onlycut-manifest-v{VERSION}-windows-x64.json"
            (assets / payload_name).write_bytes(payload)
            manifest = {
                "schemaVersion": 1,
                "version": VERSION,
                "checksums": checksums_name,
                "assets": [{
                    "name": payload_name,
                    "size": len(payload),
                    "sha256": digest
                }]
            }
            (assets / manifest_name).write_text(json.dumps(manifest), encoding="utf-8")
            (assets / checksums_name).write_text(
                f"{digest}  {payload_name}\n", encoding="utf-8"
            )
            self.assertEqual(
                ods.validate_assets(
                    VERSION, "v" + VERSION, str(assets / manifest_name),
                    str(assets), str(CONFIG)
                ),
                0
            )

    def test_actual_product_config_rejects_legacy_cutpic_asset_name(self):
        payload = b"OnlyCut MSI fixture bytes"
        digest = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            assets = Path(directory)
            legacy_name = "CutPic-Setup-x64.msi"
            checksums_name = f"onlycut-checksums-v{VERSION}-windows-x64.txt"
            manifest_name = f"onlycut-manifest-v{VERSION}-windows-x64.json"
            (assets / legacy_name).write_bytes(payload)
            manifest = {
                "schemaVersion": 1,
                "version": VERSION,
                "checksums": checksums_name,
                "assets": [{
                    "name": legacy_name,
                    "size": len(payload),
                    "sha256": digest
                }]
            }
            (assets / manifest_name).write_text(json.dumps(manifest), encoding="utf-8")
            (assets / checksums_name).write_text(
                f"{digest}  {legacy_name}\n", encoding="utf-8"
            )
            self.assertEqual(
                ods.validate_assets(
                    VERSION, "v" + VERSION, str(assets / manifest_name),
                    str(assets), str(CONFIG)
                ),
                1
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
