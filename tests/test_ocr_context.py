"""Regression cases for linguistic context and on-device rotated text."""

from pathlib import Path
import platform
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ocr  # noqa: E402

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None


def candidate(text, x=0.1, y=0.1):
    return {"text": text, "box": [x, y, 0.25, 0.05], "confidence": 0.5}


class Context(unittest.TestCase):
    def test_titles_and_prohibitions(self):
        for text in (
            "AI生成技术介绍",
            "教你用AI生成海报",
            "AI 创作分享会",
            "AI生成内容辨别指南",
            "AI绘画比赛",
            "不允许AI生成",
            "不得使用 AI 生成",
            "AI 创作征集",
            "How to make AI-generated art",
            "AI Generated Art Class",
        ):
            with self.subTest(text=text):
                self.assertEqual(ocr.classify([candidate(text)])["status"], "no")

    def test_actual_disclosures(self):
        for text in ("本图由 AI 生成", "This image was AI generated", "AI生成，仅供参考"):
            self.assertEqual(ocr.classify([candidate(text)])["status"], "yes")

    def test_no_cropped_negation(self):
        for whole in ("非 AI 生成", "AI 生成教程", "禁止使用 AI 生成"):
            rows = [candidate(whole), candidate("AI生成", 0.11)]
            self.assertEqual(ocr.classify(rows)["status"], "no")
            rows.append(candidate("AI生成", 0.44, 0.9))
            result = ocr.classify(rows)
            self.assertEqual(result["status"], "yes")
            self.assertEqual(len(result["matches"]), 1)
            self.assertEqual(result["matches"][0]["box"][1], 0.9)


FONT = Path("/System/Library/Fonts/STHeiti Medium.ttc")


@unittest.skipUnless(
    platform.system() == "Darwin" and Image and FONT.exists(), "Requires macOS and Pillow fixtures"
)
class Native(unittest.TestCase):
    def test_rotated_label_and_location(self):
        # Newly drawn text fixtures. No user image is adapted or uploaded.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.jpg"
            for angle in (90, 180, -90):
                with self.subTest(angle=angle):
                    canvas = Image.new("RGB", (1440, 900), "#27272a")
                    label = Image.new("RGB", (188, 56), "#27272a")
                    draw = ImageDraw.Draw(label)
                    draw.text(
                        (12, 7), "AI 生成", font=ImageFont.truetype(str(FONT), 32), fill="#aaaab0"
                    )
                    canvas.paste(label.rotate(angle, expand=True), (24, 26))
                    canvas.save(path, quality=63)
                    result = ocr.detect(path)
                    self.assertEqual(result["status"], "yes", msg=result)
                    x, y, w, h = result["matches"][0]["box"]
                    self.assertLess(x, 0.18)
                    self.assertLess(y, 0.25)
                    self.assertEqual(w < h, angle != 180)


if __name__ == "__main__":
    unittest.main()
