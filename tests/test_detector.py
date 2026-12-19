"""Run with unittest. The last tests require explicitly prepared local weights."""

import concurrent.futures
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import detector  # noqa: E402
from scripts import install_detector  # noqa: E402


class OfflineDetector(unittest.TestCase):
    def test_nothing_configured(self):
        with mock.patch.dict(os.environ, {"YZ_MODEL_DIR": ""}):
            row = detector.detect("unread.png")
        self.assertEqual(row["state"], "unavailable")
        self.assertIsNone(row["score"])
        self.assertEqual(row["revision"], detector.REVISION)
        self.assertEqual(json.loads(json.dumps(row)), row)

    def test_missing_and_malformed_model(self):
        with TemporaryDirectory() as path, mock.patch.dict(os.environ, {"YZ_MODEL_DIR": path}):
            self.assertIsNone(detector.detect("unread.jpg")["score"])
            weight = Path(path) / "model.onnx"
            weight.write_bytes(b"bad model")
            self.assertEqual(detector.detect("unread.jpg")["state"], "unavailable")
            with weight.open("wb") as stream:
                stream.truncate(detector.WEIGHT_BYTES)
            self.assertIn("校验", detector.detect("unread.jpg")["message"])

    def test_class_order_and_extremes(self):
        self.assertEqual(detector._fake_score([2.0, 2.0]), 0.5)
        self.assertEqual(detector._fake_score([1e9, -1e9]), 1)
        self.assertEqual(detector._fake_score([-1e9, 1e9]), 0)
        for row in [[], [math.nan, 1.0], [0.1, float("inf")], [1, 2, 3]]:
            with self.assertRaises(ValueError):
                detector._fake_score(row)

    def test_offline_installer_does_not_fetch_or_replace(self):
        with (
            TemporaryDirectory() as path,
            mock.patch.object(install_detector, "urlopen") as network,
        ):
            with self.assertRaises(ValueError):
                install_detector.prepare(path)
            existing = Path(path) / "LICENSE-pe_tiny.txt"
            existing.write_bytes(b"old")
            with self.assertRaises(ValueError):
                install_detector.prepare(path, download=True)
            self.assertEqual(existing.read_bytes(), b"old")
            network.assert_not_called()

    def test_reject_bad_download(self):
        with (
            TemporaryDirectory() as path,
            mock.patch.object(install_detector, "urlopen") as network,
        ):
            network.return_value.__enter__.return_value.read.return_value = b"incomplete"
            with self.assertRaises(ValueError):
                install_detector.prepare(path, download=True)
            self.assertEqual(list(Path(path).iterdir()), [])


@unittest.skipUnless(os.getenv("YZ_MODEL_DIR"), "Optional model not configured")
class LocalModel(unittest.TestCase):
    def test_repeatability_and_metadata_independence(self):
        import metadata

        path = next((ROOT / "samples").glob("01-*.png"))
        raw = path.read_bytes()
        before = hashlib.sha256(raw).digest()
        marked = metadata.embed(raw, "Model-Test", "Demo-01")
        with TemporaryDirectory() as folder:
            other = Path(folder) / "different.png"
            other.write_bytes(marked)
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                rows = list(pool.map(detector.detect, [path, other, path, other]))
            for row in rows:
                self.assertEqual(row["state"], "scored", msg=row["message"])
                self.assertTrue(0 <= row["score"] <= 1)
                self.assertAlmostEqual(row["score"], rows[0]["score"], places=6)
            self.assertEqual(before, hashlib.sha256(path.read_bytes()).digest())
            self.assertEqual(marked, other.read_bytes())
            self.assertIs(detector._session()[0], detector._session()[0])
            self.assertEqual(detector._session()[0].get_providers(), ["CPUExecutionProvider"])

    def test_truncated_image_and_extreme_aspect_ratio(self):
        from PIL import Image

        with TemporaryDirectory() as folder:
            path = Path(folder) / "frame.png"
            path.write_bytes(b"incomplete image")
            self.assertEqual(detector.detect(path)["state"], "error")
            Image.new("RGB", (1, 16000)).save(path)
            self.assertIsNone(detector.detect(path)["score"])


if __name__ == "__main__":
    unittest.main()
