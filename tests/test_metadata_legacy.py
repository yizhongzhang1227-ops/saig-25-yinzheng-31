"""验证旧 XMP APP1 与标准声明并存，不改写旧包或图像编码。"""
import json
from pathlib import Path
import struct
import sys
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import metadata
from test_metadata import JPEG, EXAMPLE, app_add, xmp


LEGACY = b"XMP\x00://ns.adobe.com/xap/1.0/\0"
STANDARD = b"http://ns.adobe.com/xap/1.0/\0"


def old_packet(value, image=JPEG):
    return app_add(b"\xff\xe1", LEGACY + value, image)


class LegacyPacketTests(unittest.TestCase):
    def test_insert_only_and_independent_xml_read(self):
        exif = b"Exif\0\0II*\0" + struct.pack("<IHI", 8, 0, 0)
        base = app_add(b"\xff\xe2", b"ICC_PROFILE\0\x01\x01fixture",
                       app_add(b"\xff\xe1", exif))
        for tail in (b"", b"\0"):
            body = xmp("<local:Rights>Original</local:Rights>") + tail
            raw = old_packet(body, base)
            info = metadata.inspect_image(raw)
            self.assertTrue(info["legacy_xmp"])
            self.assertTrue(info["writable"])
            out = metadata.embed(raw, "Mock-01", "XY-01")
            self.assertIn(LEGACY + body, out)
            self.assertEqual(out.count(STANDARD), 1)
            start = out.index(STANDARD) - 4
            self.assertEqual(out[start:start + 2], b"\xff\xe1")
            end = start + 2 + struct.unpack_from(">H", out, start + 2)[0]
            # 去掉测试新增段比对完整原件，只在内存中执行。
            self.assertEqual(out[:start] + out[end:], raw)
            tree = ElementTree.fromstring(out[start + 4 + len(STANDARD):end])
            value = json.loads(tree.find(".//{http://www.tc260.org.cn/ns/AIGC/1.0/}AIGC").text)
            self.assertEqual(value, EXAMPLE)
            self.assertEqual(metadata.inspect_image(out)["records"], [EXAMPLE])
            with self.assertRaises(ValueError):
                metadata.embed(out, "Other", "New")

    def test_prior_declaration_is_recorded_not_replaced(self):
        packet = xmp("<local:AIGC>" + json.dumps(EXAMPLE) + "</local:AIGC>")
        data = old_packet(packet + b"\0")
        info = metadata.inspect_image(data)
        self.assertEqual(info["records"], [EXAMPLE])
        self.assertFalse(info["writable"])
        self.assertIn("旧 APP1", info["sources"][0])
        with self.assertRaises(ValueError):
            metadata.embed(data, "Other", "New")

    def test_ambiguous_or_signed_packets_stay_read_only(self):
        for data in (old_packet(b"broken"), old_packet(xmp() + b'<?xpacket end="r"?>'),
                     old_packet(xmp(), old_packet(xmp())),
                     old_packet(xmp(), app_add(b"\xff\xe1", STANDARD + xmp())),
                     old_packet(xmp(), app_add(b"\xff\xeb", b"JP-fixture")),
                     old_packet(xmp("<local:DigitalSourceType>camera</local:DigitalSourceType>")),
                     old_packet(xmp("<local:Other>c2pa</local:Other>"))):
            self.assertFalse(metadata.inspect_image(data)["writable"])
            with self.assertRaises(ValueError):
                metadata.embed(data, "Other", "New")

    def test_original_png_jpeg_shape_stays_compatible(self):
        result = metadata.inspect_image(metadata.embed(JPEG, "Mock-01", "XY-01"))
        self.assertEqual(set(result), {"format", "width", "height", "state", "writable",
                                       "message", "records", "sources"})
