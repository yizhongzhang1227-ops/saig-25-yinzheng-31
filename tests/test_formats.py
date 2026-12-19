"""只读格式分流、预览和真实编解码。macOS 有 ImageIO 和命令行工具时运行系统验证。"""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import formats
import metadata
from test_metadata import JPEG, PNG, EXAMPLE, xmp

try:
    from PIL import Image, features
except ImportError:
    Image = features = None


def webp(*chunks):
    body = b"WEBP"
    for tag, payload in chunks:
        body += tag + struct.pack("<I", len(payload)) + payload + b"\0" * (len(payload) % 2)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def ftyp(primary, compat=b"mif1"):
    return struct.pack(">I", 16 + len(compat)) + b"ftyp" + primary + b"\0" * 4 + compat


class ContainerRules(unittest.TestCase):
    def test_recognition_precedes_decoding(self):
        for payload, kind in ((webp(), "webp"), (ftyp(b"heic"), "heic"),
                              (ftyp(b"mif1", b"heic"), "heif"), (ftyp(b"heix"), "heic"),
                              (ftyp(b"avif"), ""), (ftyp(b"mif1", b"avif"), ""),
                              (ftyp(b"hevc"), ""), (JPEG, ""), (PNG, "")):
            self.assertEqual(formats.identify(payload), kind)

    def test_unsupported_or_truncated_never_counts_as_absent(self):
        for payload in (b"GIF89a", ftyp(b"avif"), webp((b"ANIM", b"1234")),
                        webp((b"VP8X", b"\x02" + b"\0" * 9)),
                        webp((b"VP8 ", b"p"))[:-1], ftyp(b"heic") + b"\0\0\0\x10mdat",
                        ftyp(b"heic") + b"\0\0\0\x08moov"):
            with self.subTest(header=payload[:16]):
                info = metadata.inspect_image(payload)
                self.assertEqual(info["state"], "invalid")
                self.assertFalse(info["writable"])
                with self.assertRaises(ValueError):
                    formats.preview(payload)
        for source in (JPEG, PNG):
            with self.assertRaises(ValueError):
                formats.preview(source)

    def test_read_only_includes_an_explicit_limit(self):
        body = xmp("<local:AIGC>" + json.dumps(EXAMPLE) + "</local:AIGC>")
        with patch.object(formats, "_run", return_value=b'{"width":42,"height":30}'):
            for xml, count in ((body, 1), (b"<broken", 0), (xmp(), 0)):
                data = webp((b"VP8 ", b"mock"), (b"XMP ", xml))
                info = metadata.inspect_image(data)
                self.assertEqual(info["state"], "protected")
                self.assertIn("未全面覆盖", info["message"])
                self.assertEqual(len(info["records"]), count)
                self.assertFalse(info["writable"])
                with self.assertRaises(ValueError):
                    metadata.embed(data, "Mock", "New")

    def test_missing_decoder_reports_an_error(self):
        with patch.object(formats, "prepare", side_effect=ValueError("本机缺少解码组件")):
            info = metadata.inspect_image(webp((b"VP8 ", b"t")))
            self.assertEqual(info["state"], "invalid")
            self.assertIn("解码组件", info["message"])


@unittest.skipUnless(platform.system() == "Darwin", "需 macOS ImageIO")
class AppleFormats(unittest.TestCase):
    def verify_preview(self, data):
        digest = hashlib.sha256(data).hexdigest()
        jpeg = formats.preview(data)
        self.assertTrue(jpeg.startswith(b"\xff\xd8"))
        self.assertIn(digest.encode(), jpeg)
        info = metadata.inspect_image(jpeg)
        self.assertEqual(info["state"], "protected")
        self.assertIn("屏幕预览", info["message"])
        self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
        with self.assertRaises(ValueError):
            metadata.embed(jpeg, "Mock", "Screen")

    @unittest.skipUnless(features and features.check("webp"), "需要具备 WebP 编码能力的 Pillow")
    def test_true_webp_xmp_and_exif(self):
        packet = xmp("<local:AIGC>" + json.dumps(EXAMPLE) + "</local:AIGC>")
        exif = Image.Exif()
        exif[0x8769] = {0x9286: b"ASCII\0\0\0" + json.dumps({"AIGC": EXAMPLE}).encode()}
        for props in ({"xmp": packet}, {"exif": exif}):
            dst = io.BytesIO()
            Image.open(io.BytesIO(PNG)).save(dst, "WEBP", lossless=True, **props)
            data = dst.getvalue()
            info = metadata.inspect_image(data)
            self.assertEqual((info["format"], info["state"]), ("webp", "protected"))
            self.assertEqual(info["records"], [EXAMPLE])
            self.verify_preview(data)

    def test_true_hevc_still_and_generic_container(self):
        # 自有测试用图，临时转为 HEVC 主图。mif1 覆盖结构品牌识别，不代表其他编码。
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "fixture.heic"
            source = next((ROOT / "samples").glob("01-*.png"))
            subprocess.run(["/usr/bin/sips", "-s", "format", "heic", str(source),
                            "--out", str(target)], timeout=45, check=True, capture_output=True)
            original = target.read_bytes()
            for code, fmt in ((b"heic", "heic"), (b"mif1", "heif")):
                data = original[:8] + code + original[12:]
                info = metadata.inspect_image(data)
                self.assertEqual((info["format"], info["state"]), (fmt, "protected"))
                self.assertGreater(info["width"], 0)
                self.assertFalse(info["writable"])
                self.verify_preview(data)


if __name__ == "__main__":
    unittest.main()
