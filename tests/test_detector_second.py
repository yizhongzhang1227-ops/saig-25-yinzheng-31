"""Offline checks for two independent inference results and local model verification."""

import concurrent.futures
import hashlib
import io
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import detector  # noqa: E402
from scripts import install_second  # noqa: E402


class IndependentScores(unittest.TestCase):
    def test_missing_models_are_never_scored(self):
        with mock.patch.dict(os.environ, {"YZ_MODEL_DIR": ""}):
            row = detector.detect("unused.png")
        self.assertNotEqual(row["revision"], row["second"]["revision"])
        self.assertIsNone(row["conflict"])
        for element in (row, row["second"]):
            self.assertIsNone(element["score"])
            self.assertEqual(element["state"], "unavailable")

    def test_opposed_scores(self):
        # Test only conflict dispatch, not the native model's accuracy.
        for a, b, flag in (
            (0.78, 0.10, True),
            (0.11, 0.62, True),
            (0.7, 0.77, False),
            (0.1, 0.11, False),
            (0.51, None, None),
        ):

            def outcome(value):
                return dict(
                    score=value, state="unavailable" if value is None else "scored", message=""
                )

            with mock.patch.object(detector, "_one", side_effect=[outcome(a), outcome(b)]):
                row = detector.detect("unused.png")
                self.assertIs(row["conflict"], flag)
                self.assertEqual((row["score"], row["second"]["score"]), (a, b))
                if flag:
                    self.assertIn("人工", row["message"])

    def test_verify_before_install(self):
        raw = b"model data"
        digest = hashlib.sha256(raw).hexdigest()
        for problem in (raw[:-1], raw + b"x", b"x" + raw[1:]):
            with self.assertRaises(ValueError):
                install_second._check_or_copy(io.BytesIO(problem), len(raw), digest)
        out = io.BytesIO()
        install_second._check_or_copy(io.BytesIO(raw), len(raw), digest, out)
        self.assertEqual(out.getvalue(), raw)

    def test_no_remote_fetch_without_opt_in(self):
        with TemporaryDirectory() as path, mock.patch.object(install_second, "urlopen") as network:
            with self.assertRaises(ValueError):
                install_second.prepare(path)
            network.assert_not_called()
            self.assertEqual(list(Path(path).iterdir()), [])


@unittest.skipUnless(
    os.environ.get("YZ_MODEL_DIR")
    and (Path(os.environ["YZ_MODEL_DIR"]) / "second" / "model_quantized.onnx").is_file(),
    "Optional second ONNX model not configured",
)
class ViT(unittest.TestCase):
    def test_preprocessing_and_label_mapping(self):
        import numpy as np
        from PIL import Image

        with TemporaryDirectory() as path:
            target = Path(path) / "synthetic.png"
            Image.new("RGB", (144, 396), (0, 127, 255)).save(target)
            data = detector._preprocess(target, np, Image, second=True)
            self.assertEqual(data.shape, (1, 3, 224, 224))
            self.assertEqual(data.dtype, np.float32)
            self.assertTrue(data.flags.c_contiguous)
            np.testing.assert_allclose(data[0, :, 11, 15], [-1.0, 127 / 127.5 - 1, 1.0], atol=1e-6)
            model = detector._session(True)[0]
            logits = model.run(["logits"], {"pixel_values": data})[0][0]
            probs = np.exp(logits - logits.max())
            expected = float(probs[1] / probs.sum())
            result = detector.detect(target)["second"]
            self.assertEqual(result["state"], "scored", result["message"])
            self.assertAlmostEqual(result["score"], expected, places=5)
            self.assertEqual(model.get_providers(), ["CPUExecutionProvider"])
            self.assertIs(model, detector._session(True)[0])

    def test_unchanged_pixels_and_isolated_models(self):
        import metadata

        source = next((ROOT / "samples").glob("01-*.png"))
        raw = source.read_bytes()
        with TemporaryDirectory() as path:
            target = Path(path) / "with-metadata.png"
            target.write_bytes(metadata.embed(raw, "Two-Models", "T31-01"))
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                rows = list(pool.map(detector.detect, [source, target]))
            a, b = [r["second"] for r in rows]
            self.assertEqual(a["state"], "scored", a["message"])
            self.assertAlmostEqual(a["score"], b["score"], places=6)
            self.assertEqual(source.read_bytes(), raw)

    def test_reject_overlong_frame(self):
        from PIL import Image

        with TemporaryDirectory() as path:
            target = Path(path) / "narrow.png"
            Image.new("RGB", (18, 3000)).save(target)
            row = detector.detect(target)
            self.assertEqual(row["second"]["state"], "error")
            self.assertIsNone(row["second"]["score"])
            self.assertIsNone(row["conflict"])


if __name__ == "__main__":
    unittest.main()
