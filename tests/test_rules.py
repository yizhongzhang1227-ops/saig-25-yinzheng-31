"""python3 -B -m unittest discover -s tests -p test_rules.py -v"""

import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import metadata  # noqa: E402
import rules  # noqa: E402


def mark(text="AI 生成", box=(0.01, 0.02, 0.36, 0.06)):
    return {"text": text, "box": list(box), "confidence": 0.3}


def meta(label="1", **values):
    return dict(
        {
            "state": "present" if label else "none",
            "records": [{"Label": label}] if label else [],
            "width": 1600,
            "height": 900,
            "format": "jpeg",
        },
        **values,
    )


def source(**values):
    return dict(
        {
            "material": "示例",
            "kind": "自制图形",
            "source": "绘制程序",
            "license": "自有",
            "proof": "存档文件夹",
            "owner": "样图组",
            "scope": "演示使用",
        },
        **values,
    )


def row(status="yes", matches=None, **values):
    if matches is None:
        matches = [mark()] if status == "yes" else []
    return dict(
        {
            "ocr": {"status": status, "matches": matches},
            "meta": meta(),
            "review": "",
            "materials": [source()],
            "output": None,
        },
        **values,
    )


def check(result, name):
    return next(c for c in result["checks"] if c["name"] == name)


def tabs(result):
    return [t["tab"] for t in result["tasks"]]


class Rules(unittest.TestCase):
    def test_no_mutation_and_shape(self):
        original = row(materials=[], meta=meta(None))
        frozen = copy.deepcopy(original)
        result = rules.assess(original)
        self.assertEqual(frozen, original)
        self.assertEqual(set(result), {"level", "title", "summary", "checks", "tasks"})
        self.assertEqual(len(result["checks"]), 6)
        self.assertEqual(result["level"], "action")
        self.assertEqual(tabs(result), ["meta", "source"])
        for c in result["checks"]:
            self.assertEqual(set(c), {"name", "state", "detail"})
            self.assertIn(c["state"], ("ok", "review", "missing", "unknown"))
        self.assertEqual(json.loads(json.dumps(result)), result)

    def test_no_metadata_no_text(self):
        result = rules.assess(row("no", meta=meta(None)))
        self.assertEqual(result["level"], "clear")
        self.assertEqual(result["tasks"], [])
        self.assertEqual(check(result, "画面声明")["state"], "unknown")
        self.assertEqual(check(result, "原件隐式标识")["state"], "unknown")
        self.assertNotIn("合规", result["summary"])

    def test_known_ai_missing_both(self):
        result = rules.assess(row("no", meta=meta(None), materials=[source(kind="AI 生成")]))
        self.assertEqual(tabs(result), ["check", "meta", "source"])
        self.assertIn("模型记录", check(result, "来源与授权")["detail"])

    def test_declaration_is_not_the_wording_test(self):
        for text in ["AIGC", "AI Generated", "Al 生成", "即梦生成", "AI 绘制", "OpenAI 生成"]:
            with self.subTest(text=text):
                result = rules.assess(row(matches=[mark(text)]))
                self.assertEqual(check(result, "画面声明")["state"], "review")
                self.assertIn("check", tabs(result))
        for text in ["AI生成", "ＡＩ 合成", "本图由人工智能生成合成"]:
            result = rules.assess(row(matches=[mark(text)]))
            self.assertEqual(result["level"], "clear")
            self.assertEqual(check(result, "画面声明")["state"], "ok")

    def test_multiline_does_not_borrow_position(self):
        result = rules.assess(
            row(matches=[mark("AI Generated"), mark("AI生成", (0.4, 0.4, 0.18, 0.06))])
        )
        self.assertIn("第 2 处", check(result, "画面声明")["detail"])
        self.assertEqual(check(result, "边角位置")["state"], "review")
        self.assertEqual(result["level"], "review")

    def test_any_edge_not_only_corners(self):
        for box, location in [
            ((0.44, 0.9, 0.12, 0.08), "下边"),
            ((0.01, 0.42, 0.16, 0.12), "左边"),
            ((0.81, 0.02, 0.16, 0.1), "右上角"),
        ]:
            result = rules.assess(row(matches=[mark(box=box)]))
            self.assertIn(location, check(result, "边角位置")["detail"])
            self.assertEqual(check(result, "边角位置")["state"], "ok")

    def test_unreliable_orientation(self):
        sample = [mark(box=(0.01, 0.03, 0.16, 0.04))]
        # Raw 1600 x 900. The same 4% box can be 36 px or 64 px high.
        for orientation, state, distance in [
            (None, "review", "36–64 px"),
            (1, "review", "36 px"),
            (6, "ok", "64 px"),
            (8, "ok", "64 px"),
            (4, "review", "36 px"),
        ]:
            result = rules.assess(row(matches=sample, meta=meta(orientation=orientation)))
            height = check(result, "字高与清晰度")
            self.assertEqual(height["state"], state)
            self.assertIn(distance, height["detail"])
            self.assertIn("45 px", height["detail"])
            self.assertNotIn("合格", height["detail"])

    def test_ceiling_and_small_box(self):
        result = rules.assess(
            row(matches=[mark(box=(0.5, 0.01, 0.03, 0.008))], meta=meta(width=901))
        )
        height = check(result, "字高与清晰度")
        self.assertIn("偏小", height["detail"])
        result = rules.assess(row(meta=meta(width=901, height=921)))
        self.assertIn("46 px", check(result, "字高与清晰度")["detail"])

    def test_invalid_box(self):
        for b in [
            (0, 0, 0.1, 0.0),
            (-0.1, 0, 0.4, 0.9),
            (0.8, 0.8, 0.3, 0.1),
            (0.3, 0.3, 0.1, float("nan")),
            ("x",),
            [],
        ]:
            result = rules.assess(row(matches=[mark(box=b)]))
            self.assertEqual(check(result, "边角位置")["state"], "unknown")
            self.assertEqual(result["level"], "review")

    def test_human_decision_does_not_invent_boxes(self):
        result = rules.assess(row("no", review="yes"))
        self.assertIn("人工确认", check(result, "画面声明")["detail"])
        self.assertEqual(check(result, "字高与清晰度")["state"], "unknown")
        result = rules.assess(row("yes", review="no", meta=meta(None)))
        self.assertEqual(result["tasks"], [])
        self.assertEqual(check(result, "边角位置")["state"], "unknown")
        self.assertIn("人工复核", check(result, "画面声明")["detail"])

    def test_incomplete_ocr(self):
        for mode in ["error", "working", "review"]:
            result = rules.assess(row(mode, meta=meta(None)))
            self.assertEqual(tabs(result), ["check"])
            self.assertNotEqual(result["level"], "clear")
        self.assertEqual(tabs(rules.assess({})), ["meta", "source", "check"])

    def test_original_vs_copy(self):
        result = rules.assess(row(meta=meta(None), output={"meta": meta()}))
        self.assertEqual(result["tasks"], [])
        self.assertEqual(check(result, "原件隐式标识")["state"], "unknown")
        self.assertEqual(check(result, "副本隐式标识")["state"], "ok")
        result = rules.assess(row("no", meta=meta(None), output={"meta": meta()}))
        self.assertEqual(tabs(result), ["check"])
        self.assertIn("副本", result["summary"])
        result = rules.assess(row(meta=meta(None), output={"meta": meta(None)}))
        self.assertEqual(result["title"], "复验副本")

    def test_locked_invalid_uncertain(self):
        for state in ("protected", "invalid"):
            result = rules.assess(row(meta=meta(None, state=state)))
            self.assertEqual(tabs(result), ["meta"])
            self.assertNotIn("另存", result["summary"])
        for code, name in (("2", "可能"), ("3", "疑似")):
            result = rules.assess(row(meta=meta(code)))
            self.assertIn(name, result["summary"])
            self.assertEqual(result["level"], "review")

    def test_registration_priority(self):
        materials = [
            source(scope="", proof="待核实"),
            source(license="待核实"),
            source(license="未获授权"),
        ]
        result = rules.assess(row("no", materials=materials))
        self.assertIn("第 3 项未获授权", result["title"])
        self.assertEqual(result["level"], "action")
        self.assertIn("3 项待处理", check(result, "来源与授权")["detail"])
        result = rules.assess(row(materials=materials[:1]))
        self.assertIn("用途与期限、凭证位置", result["summary"])
        result = rules.assess(row(materials=materials[1:2]))
        self.assertEqual(result["level"], "review")

    def test_real_sample_files(self):
        # Exercise actual parser and readback; the OCR inputs of this unit test are synthetic.
        files = sorted((ROOT / "samples").glob("0[12]-*"))
        first = files[0].read_bytes()
        orig = metadata.inspect_image(first)
        saved = metadata.inspect_image(metadata.embed(first, "Example-01", "RULES-01"))
        result = rules.assess(row(meta=orig))
        self.assertEqual(tabs(result), ["meta"])
        result = rules.assess(row(meta=orig, output={"meta": saved}))
        self.assertEqual(result["tasks"], [])
        self.assertEqual(files[0].read_bytes(), first)
        result = rules.assess(row("no", meta=metadata.inspect_image(files[1].read_bytes())))
        self.assertEqual(tabs(result), ["check"])
        self.assertIn("原件", result["summary"])


if __name__ == "__main__":
    unittest.main()
