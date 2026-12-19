"""人工字高估测的持久化和导出，完全隔离的临时库，不监听端口。"""

import csv
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import server
import test_server as harness


class MeasureTests(unittest.TestCase):
    def setUp(self):
        self.fixture = harness.StorageTests("test_write_read_download_and_restart")
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.batch = self.fixture.bid
        self.i = self.fixture.add()
        self.data = dict(id=self.i, height=29, top=0, bottom=0.5)

    def save(self, **kwargs):
        return server.act("measure", dict(self.data, **kwargs))["measure"]

    def current(self):
        return server.snapshot(self.batch)["items"][0]["measure"]

    def test_route_rounding_orientation_and_last_value(self):
        self.assertIsNone(self.current())
        before = self.fixture.row(self.i)
        out, code = self.fixture.route("/api/measure", json.dumps(self.data).encode())
        self.assertEqual(code, 200)
        result = out["measure"]
        self.assertEqual(set(result), {"height", "top", "bottom", "px", "threshold", "ts"})
        # 43 × 29 原件，14.5 px 向上取整至 15，阈值 ceil(29/20) = 2。
        self.assertEqual((result["px"], result["threshold"]), (15, 2))
        self.assertEqual(result, self.current())
        revised = self.save(height=43, top=0.5, bottom=1)
        self.assertEqual((revised["px"], revised["threshold"]), (22, 2))
        server.init()
        server.init()
        self.assertEqual(self.current(), revised)
        self.assertEqual(self.fixture.row(self.i), before)
        with server.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM measurements").fetchone()[0], 1)
        self.assertEqual(
            sum(e["event"] == "人工估测字高" for e in server.snapshot(self.batch)["logs"]), 2
        )

    def test_invalid_measurements_never_replace_previous(self):
        prior = self.save()
        for bad in [
            dict(id=True),
            dict(id=1.1),
            dict(id=-1),
            dict(id=2**63),
            dict(height=True),
            dict(height=29.0),
            dict(height=30),
            dict(height=None),
            dict(top=True),
            dict(bottom=False),
            dict(top="0.1"),
            dict(bottom=None),
            dict(top=float("nan")),
            dict(bottom=float("inf")),
            dict(top=-0.1),
            dict(bottom=1.01),
            dict(top=0.8),
            dict(bottom=0),
            dict(bottom=0.0001),
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.save(**bad)
        for field in self.data:
            partial = dict(self.data)
            del partial[field]
            _, code = self.fixture.route("/api/measure", json.dumps(partial).encode())
            self.assertEqual(code, 400)
        self.assertEqual(prior, self.current())

    def test_export_and_work_isolation(self):
        self.fixture.add(name="同图另件.png")
        measure = self.save()
        data = json.loads(server.sheet(self.batch, "json"))
        self.assertIn("人工估测字高", data["measure_note"])
        self.assertEqual(data["works"][0]["measure"], measure)
        self.assertIsNone(data["works"][1]["measure"])
        csv_text = server.sheet(self.batch, "csv").decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        for field, value in [
            ("字高人工估测px", "15"),
            ("短边5%参考阈值px", "2"),
            ("测量整图高px", "29"),
            ("测量时间", measure["ts"]),
        ]:
            self.assertEqual(rows[0][field], value)
            self.assertEqual(rows[1][field], "")
        for full in (False, True):
            text = server.book(self.batch, full).decode()
            self.assertIn("人工估测字高 <b>15 px</b>", text)
            self.assertIn("短边 5% 参考阈值 2 px", text)
            self.assertIn("不作合规判定", text)

    def test_existing_records_without_measurement_table(self):
        # 仅在测试临时目录中复制旧版库的三张表，验证无测量表时可增量初始化。
        original = self.fixture.row(self.i)
        with server.db() as c:
            legacy = server.DATA.parent / "legacy"
            legacy.mkdir()
            c.execute("ATTACH DATABASE ? AS prior", (str(legacy / "works.sqlite3"),))
            for table in ("batches", "works", "log"):
                c.execute(f"CREATE TABLE prior.{table} AS SELECT * FROM main.{table}")
        from unittest.mock import patch

        with patch.object(server, "DATA", legacy):
            server.init()
            self.assertEqual(self.fixture.row(self.i), original)
            self.assertIsNone(self.current())
            saved = self.save()
            server.init()
            self.assertEqual(self.current(), saved)
            self.assertEqual(self.fixture.row(self.i), original)


if __name__ == "__main__":
    unittest.main()
