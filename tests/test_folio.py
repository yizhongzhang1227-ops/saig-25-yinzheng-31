"""离线审稿册。python3 -B -m unittest discover -s tests -p test_folio.py -v"""

import base64
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import folio
import metadata
import server
from test_metadata import JPEG, PNG


class Markup(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.tags, self.words = [], []
        self.feed(data.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.words.append(data)

    def attrs(self, tag):
        return [a for key, a in self.tags if key == tag]


class FolioTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory(prefix="folio-25-test-")
        self.addCleanup(sandbox.cleanup)
        root = Path(sandbox.name)
        (root / "samples").mkdir()
        patch = mock.patch.multiple(server, DATA=root / "db", ROOT=root, POOL=mock.Mock())
        patch.start()
        self.addCleanup(patch.stop)
        server.init()
        self.attack = '</title><script>boom()</script><img src="https://invalid/" onerror="X">'
        self.originals = {}
        with server.db() as c:
            for data, name in (
                (PNG, self.attack),
                (metadata.embed(JPEG, "PREV", "XY-002"), "02.jpg"),
            ):
                i = server.add(c, 1, name, data)
                self.originals[i] = data
        a, b = self.originals
        for i in [a, b]:
            fixture = dict(
                status="yes" if i == a else "review",
                matches=[dict(text=self.attack, box=[0.1, 0.1, 0.2, 0.1])],
                lines=[],
                reason="自测 OCR 输入",
            )
            with mock.patch.object(server.ocr, "detect", return_value=fixture):
                server.scan(i)
        server.act("review", dict(id=a, value="no"))
        server.act(
            "embed", dict(id=a, producer="Mock", content_id="XY-001", label="3", authorized=True)
        )
        material = dict(
            material="拍摄底片",
            kind="自摄照片",
            owner="摄影组",
            source="现场底片",
            license="自有",
            scope="仅本期",
            proof="工作本",
            model="",
            note=self.attack,
        )
        server.act("save", dict(id=a, materials=[material, dict(material, material="手写字体")]))
        with server.db() as c:
            self.items = server.summary(c, 1)
        self.items[1]["advice"] = {"summary": "原件的制作来源仍需核实。"}

    def test_full_image_roundtrip(self):
        original = json.dumps(self.items, ensure_ascii=False)
        html = folio.build("图册", self.items, self.originals, True)
        doc = Markup(html)
        sources = [image["src"].split(",", 1) for image in doc.attrs("img")]
        self.assertEqual(
            [mime for mime, _ in sources], ["data:image/png;base64", "data:image/jpeg;base64"]
        )
        self.assertEqual(
            [base64.b64decode(data, validate=True) for _, data in sources],
            list(self.originals.values()),
        )
        self.assertEqual(original, json.dumps(self.items, ensure_ascii=False))
        for row in self.items:
            self.assertIn(row["digest"], doc.words)
        self.assertIn(self.items[0]["output"]["digest"], doc.words)
        self.assertNotIn("data:image/jpeg;base64,", folio.build("无图", self.items, {}).decode())

    def test_no_images_still_has_evidence(self):
        output = folio.build("档案", self.items, {})
        text = output.decode()
        self.assertFalse(Markup(output).attrs("img"))
        self.assertNotIn("data:image/", text)
        self.assertNotIn("模拟样图，仅供演示", text)
        for expected in (
            "无图审稿册",
            "XY-001",
            "XY-002",
            "自动初判 · 有标识",
            "人工复核 · 未检出",
            "拍摄底片",
            "手写字体",
            "仅本期",
            "现场底片",
            "工作本",
            "尚未登记",
            "非权属证明",
            "原件的制作来源仍需核实。",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, text)

    def test_filter_consistency(self):
        doc = Markup(folio.build("档案", self.items, {}, True))
        self.assertEqual(
            [r["data-tags"] for r in doc.attrs("article")], ["all copy", "all todo mismatch review"]
        )
        tags = [r["data-tags"] for r in doc.attrs("a") if "data-tags" in r]
        self.assertEqual(tags, [r["data-tags"] for r in doc.attrs("article")])
        self.assertIn("模拟样图，仅供演示。", "".join(doc.words))
        self.assertEqual(len(doc.attrs("article")), 2)

    def test_no_external_sources_or_markup_injection(self):
        html = folio.build(self.attack, self.items, {}, False).decode()
        doc = Markup(html.encode())
        self.assertIn(self.attack, "".join(doc.words))
        self.assertEqual(len(doc.attrs("script")), 1)
        self.assertEqual(len(doc.attrs("style")), 1)
        self.assertFalse(doc.attrs("img"))
        for _, attrs in doc.tags:
            self.assertFalse(any(key.lower().startswith("on") for key in attrs))
            self.assertNotIn("src", attrs)
            if "href" in attrs:
                self.assertTrue(attrs["href"].startswith("#"))
        policy = next(m["content"] for m in doc.attrs("meta") if "http-equiv" in m)
        self.assertIn("default-src 'none'", policy)
        for name in ("script", "style"):
            raw = re.search(rf"<{name}>(.*?)</{name}>", html, re.S)[1].encode("utf-8")
            checksum = base64.b64encode(hashlib.sha256(raw).digest()).decode("ascii")
            self.assertIn(f"{name}-src 'sha256-{checksum}'", policy)

    def test_missing_or_changed_original_rejected(self):
        first = next(iter(self.originals))
        for invalid in (
            {first: PNG},
            {**self.originals, first: PNG + b"x"},
            {**self.originals, first: JPEG},
        ):
            with self.assertRaises(ValueError):
                folio.build("缺失测试", self.items, invalid)

    def test_empty_and_long_records(self):
        empty = Markup(folio.build("空批次", [], {}))
        self.assertFalse(empty.attrs("article"))
        self.assertIn("当前没有符合条件的作品", "".join(empty.words))
        self.items[0]["materials"] = [
            dict(self.items[0]["materials"][0], note=("甲" * 495 + str(i))) for i in range(30)
        ]
        long = folio.build("多条记录", self.items, {}).decode("utf-8")
        self.assertIn("甲" * 495 + "29", long)
        self.assertEqual(long.count('class="material"'), 30)


if __name__ == "__main__":
    unittest.main()
