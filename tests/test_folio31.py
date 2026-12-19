"""3.1 审稿册的原件留存、预览标记、无图边界、发布提示与两路得分。"""
import base64
import copy
import hashlib
from pathlib import Path
import re
import struct
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import folio
import formats
from test_folio import Markup
from test_metadata import JPEG


def sample(kind, i=1):
    # 单元测试只校验封装，真正的 ImageIO 解码另见 test_formats.py。
    if kind == "webp":
        raw = b"RIFF\x04\0\0\0WEBP"
    else:
        major = b"heic" if kind == "heic" else b"mif1"
        raw = struct.pack(">I", 20) + b"ftyp" + major + b"\0" * 4 + b"heic"
    stamp = "2026-12-19T17:01:00+08:00"
    row = dict(
        id=i, name=f"图样-{i}.{kind}", ts=stamp, review="", size=len(raw), output=None,
        digest=hashlib.sha256(raw).hexdigest(),
        ocr=dict(status="yes", matches=[dict(text="AI 生成", box=[0.1, 0, .2, .1])]),
        meta=dict(width=300, height=250, format=kind, records=[], state="protected",
                  message="仅供查看，标识未全面覆盖"),
        materials=[], advice={"summary": "请核实提供方记录。"},
        layers=dict(state="partial", ts=stamp, certificate={"state": "unavailable"},
                    watermark={"state": "unavailable"}, synthid={"state": "unchecked"},
                    model=dict(state="unavailable", score=None),
                    verdict={"title": "来源待核", "detail": "请保留原件。"}),
        gate=dict(state="amber", label="需要复核", title="保留原格式文件",
                  summary="检查原始声明", comparison="未获得评分", conflict=False,
                  tasks=[dict(title="保留原格式文件"), dict(title="后续事项", detail="补查授权")]),
    )
    return row, raw


class Folio31(unittest.TestCase):
    def test_separate_original_and_display(self):
        for kind in ("webp", "heic", "heif"):
            row, original = sample(kind)
            before = copy.deepcopy(row)
            with patch.object(formats, "preview", return_value=JPEG) as process:
                output = folio.build("图文测试", [row], {1: original}).decode()
                process.assert_called_once_with(original)
            markup = Markup(output.encode())
            self.assertEqual(len(markup.attrs("img")), 1)
            self.assertEqual(markup.attrs("img")[0]["data-preview"], kind)
            src = markup.attrs("img")[0]["src"]
            self.assertTrue(src.startswith("data:image/jpeg;base64,"))
            self.assertEqual(base64.b64decode(src.split(",", 1)[1]), JPEG)
            self.assertEqual(markup.attrs("template"), [
                {"data-original": kind, "data-sha256": row["digest"]}
            ])
            saved = re.search(r"<template [^>]+>(.*?)</template>", output)[1]
            self.assertEqual(base64.b64decode(saved, validate=True), original)
            self.assertEqual(output.count(saved), 1)
            self.assertIn("仅供检查 · 非原件", "".join(markup.words))
            self.assertIn("放大预览", output)
            self.assertEqual(before, row)

    def test_text_copy_never_builds_or_contains_a_picture(self):
        row, raw = sample("heic")
        with patch.object(formats, "preview", side_effect=AssertionError("无图版不应生成预览")):
            output = folio.build("无图测试", [row], {}).decode()
        self.assertNotIn(base64.b64encode(raw).decode(), output)
        self.assertNotIn("data:image/", output)
        self.assertNotIn("<template", output)
        self.assertIn(row["digest"], output)
        self.assertIn("保留原格式文件", output)
        self.assertIn("请核实提供方记录。", output)

    def test_wrong_original_or_failed_preview_does_not_export(self):
        row, raw = sample("heif")
        with patch.object(formats, "preview", side_effect=ValueError("无法打开")) as process:
            with self.assertRaises(ValueError):
                folio.build("测试", [row], {1: raw + b"wrong"})
            process.assert_not_called()
            with self.assertRaisesRegex(ValueError, "无法打开"):
                folio.build("测试", [row], {1: raw})

    def test_gate_and_disagreement_remain_distinct(self):
        row, _ = sample("webp")
        row["layers"]["model"] = dict(state="scored", score=.916228, model="模型甲",
                                      second=dict(state="scored", score=.20123, model="模型乙"))
        row["gate"].update(state="red", label="标识缺口", conflict=True,
                           title="补核画面标识", comparison="两个模型方向不同")
        output = folio.build("文字测试", [row], {}).decode()
        for value in ("标识缺口", "先处理", "补核画面标识", "检查原始声明", "后续事项", "补查授权",
                      "91.6 / 100", "20.1 / 100", "模型甲 [8]", "模型乙 [9]", "非概率",
                      "证据冲突", "两个模型方向不同", "CapCheck ViT-B/16"):
            with self.subTest(value=value):
                self.assertIn(value, output)
        self.assertEqual(output.count(" / 100"), 2)

    def test_untrusted_fields_escaped_and_no_false_zero(self):
        row, _ = sample("heic")
        text = '<a href="javascript:bad()">bad</a>'
        row["gate"].update(summary=text, title=text, comparison=text, label=text)
        row["layers"]["model"]["second"] = dict(state="error", score=None, model=text)
        output = folio.build("安全测试", [row], {}).decode()
        self.assertNotIn(text, output)
        self.assertIn(text, "".join(Markup(output.encode()).words))
        self.assertIn("评分失败", output)
        self.assertNotIn(" / 100", output)
        self.assertNotIn("data:image/", output)


if __name__ == "__main__":
    unittest.main()
