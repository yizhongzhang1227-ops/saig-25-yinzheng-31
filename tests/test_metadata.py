"""python3 -B -m unittest discover -s tests -p test_metadata.py -v"""

import base64
import json
from pathlib import Path
import struct
import sys
import unittest
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from metadata import embed, inspect_image

# 本项目生成的 43×29 纯色图，解码测试无需 Pillow 或联网。
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACsAAAAdCAIAAAC8HAInAAAAQ0lEQVR4nO2QsQ0AIACDsBc6uvv/DyZ6RB3gAQhjrk2VdPUWXEKbtAOwAB/gAx88Qpu0A7AAH+ADHzxCm7QDsIAPHhwUoAFFbMBOOgAAAABJRU5ErkJggg=="
)
JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAdACsDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDlqKKK2MwooooAKKKKACiiigAooooAKKKKAP/Z"
)
XP = b"XML:com.adobe.xmp\0\0\0\0\0"
XJ = b"http://ns.adobe.com/xap/1.0/\0"
TC = "http://www.tc260.org.cn/ns/AIGC/1.0/"
EXAMPLE = dict(
    Label="1",
    ContentProducer="Mock-01",
    ProduceID="XY-01",
    ReservedCode1="",
    ContentPropagator="Mock-01",
    PropagateID="XY-01",
    ReservedCode2="",
)
WRAPPED = json.dumps({"AIGC": EXAMPLE}).encode()


def png_add(tag, payload, image=PNG):
    block = tag + payload
    return (
        image[:33]
        + struct.pack(">I", len(payload))
        + block
        + struct.pack(">I", zlib.crc32(block))
        + image[33:]
    )


def app_add(marker, value, image=JPEG):
    return image[:2] + marker + struct.pack(">H", len(value) + 2) + value + image[2:]


def xmp(text="", attr=""):
    return (
        f'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        f'<rdf:Description rdf:about="" xmlns:local="{TC}" {attr}>{text}</rdf:Description>'
        f"</rdf:RDF></x:xmpmeta>"
    ).encode()


class ImageLabels(unittest.TestCase):
    def blocked(self, data, reason=None):
        result = inspect_image(data)
        self.assertFalse(result["writable"])
        if reason:
            self.assertEqual(result["state"], reason)
        with self.assertRaises(ValueError):
            embed(data, "New", "TEST-NEW")
        return result

    def test_png_readback(self):
        original = png_add(b"tEXt", b"copyright\0original")
        for label in "123":
            result = embed(original, "示例 <&>", "A-99", label)
            end = 45 + struct.unpack_from(">I", result, 33)[0]
            self.assertEqual(result[37:41], b"iTXt")
            self.assertEqual(result[:33] + result[end:], original)
            self.assertEqual(result[41 : 41 + len(XP)], XP)
            xml = ET.fromstring(result[41 + len(XP) : end - 4])
            value = json.loads(xml.find(".//{" + TC + "}AIGC").text)
            self.assertEqual(
                value,
                dict(
                    EXAMPLE,
                    Label=label,
                    ContentProducer="示例 <&>",
                    ProduceID="A-99",
                    ContentPropagator="示例 <&>",
                    PropagateID="A-99",
                ),
            )
            self.assertEqual(self.blocked(result, "present")["records"], [value])

    def test_jpeg_readback(self):
        result = embed(JPEG, "Mock-01", "XY-01")
        start = result.index(b"\xff\xe1")
        end = start + 2 + struct.unpack_from(">H", result, start + 2)[0]
        self.assertEqual(result[:start] + result[end:], JPEG)
        self.assertEqual(result[start + 4 : start + 4 + len(XJ)], XJ)
        root = ET.fromstring(result[start + 4 + len(XJ) : end])
        self.assertEqual(json.loads(root.find(".//{" + TC + "}AIGC").text), EXAMPLE)
        self.assertEqual(self.blocked(result, "present")["records"], [EXAMPLE])

    def test_existing_xmp_retained(self):
        prior = "<local:Other>ORIGINAL</local:Other>"
        xml = xmp(prior)
        for original in (app_add(b"\xff\xe1", XJ + xml), png_add(b"iTXt", XP + xml)):
            marked = embed(original, "Mock-01", "XY-01")
            self.assertIn(prior.encode(), marked)
            self.assertEqual(marked.count(b"<rdf:RDF "), 1)
            self.assertEqual(marked.count(b"<TC260:AIGC>"), 1)
            self.assertEqual(self.blocked(marked, "present")["records"], [EXAMPLE])

    def test_other_xmp_attributes_and_elements(self):
        for packet in (
            xmp(attr="local:AIGC='" + json.dumps(EXAMPLE) + "'"),
            xmp("<local:AIGC>" + WRAPPED.decode() + "</local:AIGC>"),
        ):
            for variant in (app_add(b"\xff\xe1", XJ + packet), png_add(b"iTXt", XP + packet)):
                self.assertEqual(self.blocked(variant, "present")["records"], [EXAMPLE])

    def test_legacy_png(self):
        for tag, value in (
            (b"tEXt", b"AIGC\0" + WRAPPED),
            (b"zTXt", b"AIGC\0\0" + zlib.compress(WRAPPED)),
            (b"iTXt", b"AIgc\0\1\0zh\0\0" + zlib.compress(WRAPPED)),
        ):
            self.assertEqual(self.blocked(png_add(tag, value), "present")["records"], [EXAMPLE])

    def test_legacy_exif_user_comment(self):
        for encoded in (
            b"ASCII\0\0\0" + WRAPPED,
            b"UNICODE\0" + WRAPPED.decode().encode("utf-16-be"),
        ):
            header = b"Exif\0\0II*\0" + struct.pack("<I", 8)
            ifd0 = struct.pack("<HHHIII", 1, 0x8769, 4, 1, 26, 0)
            sub = struct.pack("<HHHIII", 1, 0x9286, 7, len(encoded), 44, 0)
            self.assertEqual(
                self.blocked(app_add(b"\xff\xe1", header + ifd0 + sub + encoded), "present")[
                    "records"
                ],
                [EXAMPLE],
            )

    def test_preserve_signatures(self):
        for value in (
            png_add(b"caBX", b"fixture"),
            png_add(b"dSIG", b"fixture"),
            app_add(b"\xff\xeb", b"JP-fixture"),
            app_add(b"\xff\xe2", b"MPF\0fixture"),
            app_add(b"\xff\xe1", XJ + xmp() + b'<?xpacket end="r"?>'),
        ):
            self.blocked(value, "protected")

    def test_corruption(self):
        for data in (
            JPEG[:11],
            JPEG[:-2],
            PNG[:-1],
            PNG + b"body",
            PNG[:50] + b"BAD" + PNG[53:],
            app_add(b"\xff\xe1", XJ + b"<broken"),
            b"",
            b"not a PNG file",
            png_add(b"iTXt", XP + b'<!DOCTYPE foo [<!ENTITY a "malformed">]>' + xmp()),
            png_add(b"zTXt", b"AIGC\0\0" + zlib.compress(b"a" * 1048577)),
        ):
            self.blocked(data, "invalid")

    def test_multiple_labels_and_bad_values(self):
        single = png_add(b"tEXt", b"AIGC\0" + WRAPPED)
        duplicate = png_add(b"tEXt", b"AIGC\0" + WRAPPED, single)
        self.assertEqual(self.blocked(duplicate, "protected")["records"], [EXAMPLE, EXAMPLE])
        for value in (b'{"Label":"1"}', b'{"Label":"1","Label":"3"}', b"unknown"):
            self.blocked(png_add(b"tEXt", b"AIGC\0" + value), "protected")

    def test_invalid_input(self):
        for choices in (
            ("", "1", "1"),
            ("X", "", "1"),
            ("X", "Y", 1),
            ("X", "Y", "4"),
            ("X", "A\nB", "1"),
            ("X", "a" * 129, "1"),
        ):
            with self.assertRaises(ValueError):
                embed(PNG, *choices)


if __name__ == "__main__":
    unittest.main()
