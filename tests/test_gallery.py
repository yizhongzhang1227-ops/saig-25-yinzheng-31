"""Real work samples, independent from the 20 geometric illustrations."""

from pathlib import Path
import unittest
import sys
import concurrent.futures
import platform

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ocr, metadata


class RealLabels(unittest.TestCase):
    def test_illustration_declarations(self):
        for text in [
            "AI 意象插画 • Al illustration",
            "AI插畫",
            "Al illustration",
            "AI 插画与合成配音",
            "人工智能意象插画",
        ]:
            self.assertEqual(ocr._kind(text), "yes", text)
        for text in [
            "AI插画入门",
            "AI插画课程",
            "AI 插画展览",
            "非AI插画",
            "AI illustration workshop",
            "AI客服",
            "人工绘制",
        ]:
            self.assertNotEqual(ocr._kind(text), "yes", text)

    @unittest.skipUnless(platform.system() == "Darwin", "Apple Vision requires macOS")
    def test_wuhan_images(self):
        files = sorted(f for f in (ROOT / "portfolio").glob("*") if f.suffix in (".jpg", ".png"))
        self.assertEqual(len(files), 6)
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            for f, r in zip(files, ex.map(ocr.detect, files)):
                self.assertEqual("yes", r["status"], f.name)
                self.assertTrue(r["matches"])
        self.assertFalse(metadata.inspect_image(files[3].read_bytes())["writable"])
