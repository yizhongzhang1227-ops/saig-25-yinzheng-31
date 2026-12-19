"""印证 3.0 审稿册输出测试。只构造展示层状态，真实校验另见各模块测试。"""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import folio
import test_folio as harness


class LayerFolioTests(unittest.TestCase):
    def setUp(self):
        fixture = harness.FolioTests("test_no_images_still_has_evidence")
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.images = fixture.originals
        self.rows = fixture.items
        self.rows[1].pop("layers", None)  # 第二张模拟旧记录，不读取当前环境的实际分数。
        self.evidence = {
            "state": "ready", "ts": "2026-12-19T16:45:00+08:00",
            "certificate": dict(state="trusted", signer="测试签名者", tool="测试工具",
                                tool_version="1.0", creation="generated", timestamp_trusted=False),
            "watermark": dict(state="detected", scheme="dwtDct", marker="SDXL"),
            "synthid": dict(state="detected", via="web", checked_at="2026-12-19T16:45:01+08:00"),
            "model": dict(state="scored", score=0.91234, model="样例模型", revision="0123456789abcdef"),
            "verdict": dict(kind="generated", title="模拟来源提示", detail="请核实来源。"),
        }
        self.rows[0]["layers"] = self.evidence

    def render(self, full=False):
        return folio.build("自查测试", self.rows, self.images if full else {}).decode()

    def test_five_signals_and_clear_consent_boundary(self):
        before = copy.deepcopy(self.rows)
        for full in (True, False):
            html = self.render(full)
            for text in ("01　显式标识", "02　原件隐式标识", "03　C2PA 凭证", "04　像素水印",
                         "05　生成类评分", "时间戳未受信", "测试签名者", "测试工具 / 1.0",
                         "本机 SD V1 / SDXL　检出 SDXL", "SynthID 检出", "官网结果人工登记",
                         "按原件摘要匹配", "91.2 / 100", "非概率", "模拟来源提示",
                         "尚未确认可见角标", "打开本册均不会上传图片"):
                with self.subTest(text=text):
                    self.assertIn(text, html)
            self.assertNotIn("91.2%", html)
            self.assertEqual(html.count("data:image/"), 2 if full else 0)
            self.assertIn('data-filter="signed_gap"', html)
            self.assertNotIn("OpenAI API 返回记录", html)
        self.assertEqual(self.rows, before)

    def test_revision_and_api_are_kept_separate(self):
        self.rows[0]["review"] = "yes"
        self.evidence["certificate"].update(creation="edited", timestamp_trusted=True)
        self.evidence["synthid"].update(via="api", state="not_detected")
        self.evidence["model"]["score"] = 0
        text = self.render()
        self.assertIn("OpenAI API 返回记录", text)
        self.assertIn("SynthID 未检出", text)
        self.assertIn("记录生成式编辑或置入", text)
        self.assertIn("时间戳可信", text)
        self.assertIn("0.0 / 100", text)
        self.assertNotIn('data-filter="signed_gap"', text)
        self.assertNotIn("尚未确认可见角标", text)

    def test_partial_evidence_is_not_negative(self):
        self.evidence.update(state="partial", certificate={"state": "untrusted"},
                             model={"state": "unavailable", "score": None},
                             synthid={"state": "unchecked"}, watermark={"state": "error"},
                             verdict={"kind": "unknown", "title": "来源未确认"})
        text = self.render()
        for needle in ("部分可用", "签名未受信", "SynthID 未核验", "检查失败", "未启用"):
            self.assertIn(needle, text)
        self.assertNotIn(" / 100", text)
        self.assertNotIn("签名可信", text)
        self.assertNotIn("SynthID 未检出", text)
        self.assertNotIn("本机 SD V1 / SDXL　未检出", text)

    def test_legacy_and_new_data_are_safe(self):
        payload = '<img src="https://invalid.local"><script>bad()</script>'
        self.evidence["certificate"]["signer"] = payload
        self.evidence["verdict"]["title"] = payload
        self.evidence["model"]["model"] = payload
        self.evidence["model"]["score"] = float("nan")
        html = self.render()
        self.assertNotIn(payload, html)
        self.assertNotIn("nan / 100", html)
        self.assertEqual(len(harness.Markup(html.encode()).attrs("img")), 0)
        for row in self.rows:
            row.pop("layers", None)
        self.assertIn("副本字段", self.render())
        self.assertNotIn("C2PA 凭证", self.render())


if __name__ == "__main__":
    unittest.main()
