"""3.1 editorial checks and the opt-in verifier. SQLite in memory, no network or web server."""

import copy
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import gate  # noqa: E402
import layers  # noqa: E402
import queue31  # noqa: E402
import rules  # noqa: E402
import server  # noqa: E402
from test_metadata import PNG, JPEG  # noqa: E402


def fixture(ocr="no", scores=(0.1, 0.2), certificate=None, kind="自摄照片", declaration=False):
    material = dict(
        material="小样",
        kind=kind,
        license="自有",
        owner="示例工作室",
        source="制作过程",
        proof="档案 1",
        scope="测试使用",
        model="示例版本" if kind == "AI 生成" else "",
    )
    first, second = scores
    model = dict(state="scored", score=first, second=dict(state="scored", score=second))
    marks = (
        [dict(text="AI 生成", box=[0.04, 0.04, 0.25, 0.09], confidence=0.6)] if ocr == "yes" else []
    )
    meta = dict(
        format="png",
        writable=not declaration,
        width=800,
        height=600,
        state="present" if declaration else "none",
        records=[{"Label": "1"}] if declaration else [],
    )
    entry = dict(
        name="样图.png",
        batch=11,
        digest=hashlib.sha256(PNG).hexdigest(),
        meta=meta,
        ocr=dict(status=ocr, matches=marks),
        review="",
        materials=[material],
        layers=dict(
            state="ready",
            model=model,
            watermark=dict(state="not_detected"),
            synthid=dict(state="unchecked"),
            certificate=certificate or dict(state="absent"),
        ),
    )
    entry["advice"] = rules.assess(entry)
    return entry


class Editorial(unittest.TestCase):
    def test_clean_record_and_no_mutation(self):
        row = fixture()
        original = copy.deepcopy(row)
        result = gate.evaluate(row)
        self.assertEqual(row, original)
        self.assertEqual(
            (result["state"], result["tasks"], result["agreement"]), ("green", [], "low")
        )
        self.assertNotIn("允许发布", result["summary"])

    def test_trusted_missing_visible(self):
        for creation in ("generated", "edited"):
            row = fixture(certificate=dict(state="trusted", creation=creation), scores=(0.7, 0.8))
            result = gate.evaluate(row)
            self.assertEqual(result["state"], "red")
            self.assertEqual(result["tasks"][0]["tab"], "preview")
            self.assertTrue(any(t["tab"] == "meta" for t in result["tasks"]))
            self.assertEqual(row["ocr"]["status"], "no")

    def test_conflicts_never_grant_origin(self):
        photo = gate.evaluate(fixture(scores=(0.8, 0.92)))
        self.assertEqual(photo["state"], "amber")
        self.assertTrue(photo["conflict"])
        self.assertIn("摄影", photo["title"])
        for scores, expected in [
            ((0.08, 0.91), "split"),
            ((0.5, 0.49), "split"),
            ((0.95, 0.55), "spread"),
        ]:
            with self.subTest(scores=scores):
                result = gate.evaluate(fixture(kind="其他", scores=scores))
                self.assertEqual(result["agreement"], expected)
                self.assertEqual(result["state"], "amber")
                self.assertTrue(result["conflict"])
                self.assertIn("trace", [t["tab"] for t in result["tasks"]])

    def test_incomplete_decisions_are_not_negatives(self):
        row = fixture(ocr="working")
        self.assertEqual(gate.evaluate(row)["state"], "wait")
        row = fixture(ocr="error", certificate=dict(state="trusted", creation="generated"))
        self.assertEqual(gate.evaluate(row)["state"], "amber")
        row = fixture()
        row["layers"]["state"] = "partial"
        row["layers"]["model"]["second"] = dict(state="unavailable", score=None)
        result = gate.evaluate(row)
        self.assertEqual((result["state"], result["agreement"]), ("amber", "single"))
        self.assertEqual(gate.compare({"state": "scored", "score": float("nan")}), "none")
        self.assertEqual(gate.compare({"state": "unavailable", "score": 0.9}), "none")

    def test_manual_height_and_review_override(self):
        row = fixture(
            "yes", (0.8, 0.9), dict(state="trusted", creation="generated"), "AI 生成", True
        )
        self.assertEqual(gate.evaluate(row)["state"], "green")
        row["measure"] = dict(px=29, threshold=30)
        result = gate.evaluate(row)
        self.assertEqual(result["state"], "red")
        self.assertIn("字高", result["title"])
        row["measure"]["px"] = 30
        self.assertEqual(gate.evaluate(row)["state"], "green")
        row["review"] = "no"
        self.assertEqual(gate.evaluate(row)["state"], "red")
        self.assertEqual(row["ocr"]["status"], "yes")

    def test_untrusted_and_weak_clues_require_review_only(self):
        row = fixture(certificate=dict(state="invalid"))
        self.assertTrue(gate.evaluate(row)["conflict"])
        self.assertEqual(gate.evaluate(row)["state"], "amber")
        for source in ("synthid", "watermark"):
            row = fixture()
            row["layers"][source] = {"state": "detected"}
            self.assertEqual(gate.evaluate(row)["state"], "amber")
        row = fixture(declaration=True)
        row["meta"]["records"] = [dict(Label="3")]
        self.assertEqual(gate.evaluate(row)["state"], "amber")

    def test_untrusted_signature_requires_manual_review(self):
        row = fixture(certificate=dict(state="untrusted", creation="unknown"))
        result = gate.evaluate(row)
        self.assertEqual(result["state"], "amber")
        self.assertTrue(any(t["tab"] == "trace" for t in result["tasks"]))
        self.assertNotIn("可信创建签名", result["summary"])

    def test_single_ai_material_does_not_establish_a_missing_label(self):
        for has_other in (True, False):
            with self.subTest(mixed=has_other):
                row = fixture(kind="AI 生成")
                if has_other:
                    row["materials"].extend(fixture()["materials"])
                row["advice"] = rules.assess(row)
                result = gate.evaluate(row)
                self.assertEqual(result["state"], "amber")
                self.assertTrue(result["tasks"])

    def test_failed_recognition_takes_precedence_over_retained_review(self):
        for review in ("yes", "no"):
            with self.subTest(review=review):
                row = fixture("error", certificate=dict(state="trusted", creation="edited"))
                row["review"] = review
                row["measure"] = {"px": 5, "threshold": 30}
                row["advice"] = rules.assess(row)
                result = gate.evaluate(row)
                self.assertEqual(result["state"], "amber")
                self.assertEqual(result["tasks"][0]["tab"], "check")

    def test_missing_license_evidence_cannot_look_complete(self):
        for key, value in [
            ("proof", "待核实"),
            ("model", ""),
            ("license", "未获授权"),
            ("license", "待核实"),
            ("license", "待确认"),
        ]:
            with self.subTest(key=key):
                row = fixture(
                    "yes",
                    (0.89, 0.93),
                    dict(state="trusted", creation="generated"),
                    "AI 生成",
                    True,
                )
                row["materials"][0][key] = value
                row["advice"] = rules.assess(row)
                self.assertTrue(any(t["tab"] == "source" for t in row["advice"]["tasks"]))
                result = gate.evaluate(row)
                self.assertNotEqual(result["state"], "green")
                self.assertTrue(any(t["tab"] == "source" for t in result["tasks"]))

    def test_read_only_gallery_summary_omits_write_advice(self):
        row = fixture("yes", (0.8, 0.9))
        with closing(sqlite3.connect(":memory:")) as conn:
            conn.row_factory = sqlite3.Row
            conn.executescript("""
                CREATE TABLE works(id INTEGER PRIMARY KEY,batch INTEGER,name TEXT,ts TEXT,digest TEXT,
                    size INTEGER,meta TEXT,ocr TEXT,review TEXT,materials TEXT,output TEXT,elapsed REAL);
                CREATE TABLE measurements(work_id INTEGER PRIMARY KEY,record TEXT);
                CREATE TABLE evidence_v3(work_id INTEGER PRIMARY KEY,digest TEXT,analysis TEXT);
                CREATE TABLE provider_v3(id INTEGER PRIMARY KEY,digest TEXT,result TEXT,proof BLOB);
            """)
            conn.execute(
                "INSERT INTO works VALUES(1,-25,'对照.png','',?,1,?,?,'',?,NULL,0)",
                (
                    row["digest"],
                    json.dumps(row["meta"]),
                    json.dumps(row["ocr"]),
                    json.dumps(row["materials"]),
                ),
            )
            conn.execute(
                "INSERT INTO evidence_v3 VALUES (1,?,?)", (row["digest"], json.dumps(row["layers"]))
            )
            record = server.summary(conn, -25)[0]
        meta = [t["detail"] for t in record["gate"]["tasks"] if t["tab"] == "meta"]
        self.assertTrue(meta)
        self.assertFalse(any("可在新副本写入" in line for line in meta), meta)

    def test_protected_original_and_report_escaping(self):
        row = fixture("yes", (0.8, 0.9))
        row["batch"] = -25
        row["name"] = "示例 <图>.png"
        row["gate"] = gate.evaluate(row)
        tasks = [t["detail"] for t in row["gate"]["tasks"] if t["tab"] == "meta"]
        self.assertTrue(tasks)
        self.assertFalse(any("可在新副本写入" in x for x in tasks))
        html = gate.report([row], "批次 <样例>").decode("utf-8")
        self.assertIn("&lt;图&gt;", html)
        self.assertIn("&lt;样例&gt;", html)
        self.assertNotIn("<图>", html)


class OfflineQueue(unittest.TestCase):
    """Control thread dispatch to test stop-before-send and changes after selection."""

    def patch(self, patcher):
        value = patcher.start()
        self.addCleanup(patcher.stop)
        return value

    def setUp(self):
        self.patch(
            mock.patch.dict(
                os.environ,
                {
                    "OPENAI_API_KEY": "local-test-placeholder",
                    "SAIG_API_KEY": "not-a-provider-key",
                    "YZ_GUIDE_OFFLINE": "1",
                },
            )
        )
        # Even an accidental removal of the transport mock should leave networking disabled.
        self.dns = self.patch(
            mock.patch("socket.getaddrinfo", side_effect=AssertionError("No DNS"))
        )
        self.connect = self.patch(
            mock.patch("socket.create_connection", side_effect=AssertionError("No network"))
        )
        self.transport = self.patch(mock.patch.object(layers.http.client, "HTTPSConnection"))
        self.patch(mock.patch.object(layers.ssl, "create_default_context", return_value=object()))
        self.conn = self.transport.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"results":[{"type":"synthid","outcome":"detected"}]}'
        self.patch(mock.patch.object(queue31, "_JOBS", {}))
        self.worker = mock.Mock()
        self.patch(mock.patch.object(queue31, "threading", SimpleNamespace(Thread=self.worker)))
        self.patch(mock.patch.object(queue31, "time", SimpleNamespace(sleep=lambda delay: None)))
        self.sql = sqlite3.connect(":memory:")
        self.sql.row_factory = sqlite3.Row
        self.addCleanup(self.sql.close)
        self.sql.executescript("""
            CREATE TABLE works(id INTEGER PRIMARY KEY,batch INTEGER,name TEXT,digest TEXT,original BLOB,meta TEXT);
            CREATE TABLE provider_v3(id INTEGER PRIMARY KEY,digest TEXT,result TEXT,proof BLOB);
            CREATE TABLE log(id INTEGER PRIMARY KEY,batch INTEGER,ts TEXT,event TEXT,detail TEXT);
            CREATE TABLE batches(id INTEGER PRIMARY KEY,name TEXT,created TEXT);
            INSERT INTO batches VALUES(11,'内存样本','2026');
        """)
        self.keys = []
        for i, batch, data, fmt in [
            (1, 11, PNG, "png"),
            (2, 11, JPEG, "jpeg"),
            (3, 11, PNG, "png"),
            (4, 12, PNG, "png"),
            (5, 11, PNG, "heic"),
        ]:
            digest = hashlib.sha256(data).hexdigest()
            self.keys.append(dict(id=i, digest=digest))
            self.sql.execute(
                "INSERT INTO works VALUES (?,?,?,?,?,?)",
                (i, batch, "仅本地" + str(i), digest, data, json.dumps(dict(format=fmt))),
            )
        self.sql.commit()

    def tearDown(self):
        self.dns.assert_not_called()
        self.connect.assert_not_called()

    @contextmanager
    def db(self):
        with self.sql:
            yield self.sql

    def receipts(self):
        return [
            json.loads(row[0])
            for row in self.sql.execute("SELECT result FROM provider_v3 ORDER BY id")
        ]

    def start(self, **opts):
        payload = dict(confirmed=True, batch=11, files=self.keys[:2])
        payload.update(opts)
        return queue31.start(self.db, server.audit, payload)

    def run_worker(self):
        self.worker.return_value.start.assert_called_once()
        kwargs = self.worker.call_args.kwargs
        kwargs["target"](*kwargs["args"])
        job = queue31.status(11)
        self.assertFalse(job["running"])
        return [x["state"] for x in job["entries"]]

    def test_dev_config_key_scoping_and_snapshot(self):
        # Run the real API availability check with a mock inventory and the in-memory DB.
        with (
            mock.patch.object(server, "db", self.db),
            mock.patch.object(server, "summary", return_value=[]),
            mock.patch.object(server.bench, "get", return_value=None),
        ):
            for fake, available in [("  ", False), ("example-test-only", True)]:
                with mock.patch.dict(os.environ, {"OPENAI_API_KEY": fake}):
                    view = server.snapshot(11)
                    self.assertIs(view["api_available"], available)
                    self.assertNotIn("example-test-only", json.dumps(view))
                    self.assertNotIn("not-a-provider-key", json.dumps(view))
                    if not available:
                        with self.assertRaises(ValueError):
                            self.start()
        self.worker.assert_not_called()
        self.transport.assert_not_called()

    def test_selection_is_explicit_and_bound_to_batch(self):
        for flag in (None, False, "true", 1):
            with self.assertRaises(ValueError):
                self.start(confirmed=flag)
        bad_digest = dict(self.keys[1], digest="0" * 64)
        for files in [
            [],
            self.keys * 21,
            [self.keys[3]],
            [self.keys[4]],
            [dict(id=True)],
            [self.keys[0], bad_digest],
        ]:
            with self.assertRaises(ValueError):
                self.start(files=files)
        self.transport.assert_not_called()
        self.worker.assert_not_called()
        self.assertIsNone(queue31.status(11))

    def test_digest_rechecked_immediately_before_transmission(self):
        self.start(files=self.keys[:1])
        with self.db() as c:
            c.execute("UPDATE works SET original=? WHERE id=1", (JPEG,))
        self.assertEqual(self.run_worker(), ["failed"])
        self.transport.assert_not_called()
        self.assertEqual(self.receipts(), [])

    def test_authorized_batch_deduplicates_and_preserves_originals(self):
        job = self.start(files=self.keys[:3] + self.keys[:1])
        self.assertEqual([item["id"] for item in job["entries"]], [1, 2])
        job["entries"].clear()
        self.assertEqual(len(queue31.status(11)["entries"]), 2)
        with self.assertRaises(ValueError):
            self.start(files=self.keys[:1])
        self.assertEqual(self.run_worker(), ["done", "done"])
        self.assertEqual(self.transport.call_count, 2)
        self.assertEqual(self.conn.close.call_count, 2)
        self.assertEqual(
            [v["digest"] for v in self.receipts()], [k["digest"] for k in self.keys[:2]]
        )
        for call, data in zip(self.conn.request.call_args_list, [PNG, JPEG]):
            method, path, body, headers = call.args
            self.assertEqual((method, path), ("POST", "/v1/content_provenance_checks"))
            self.assertIn(data, body)
            self.assertNotIn("仅本地".encode(), body)
            self.assertEqual(headers.get("Authorization"), "Bearer local-test-placeholder")
        self.assertEqual(self.transport.call_args.args[:2], ("api.openai.com", 443))
        self.assertEqual(
            [x[0] for x in self.sql.execute("SELECT original FROM works WHERE id<=2 ORDER BY id")],
            [PNG, JPEG],
        )
        self.assertNotIn("local-test-placeholder", json.dumps(queue31.status(11)))

    def test_configuration_removed_after_start(self):
        self.start()
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            self.assertEqual(self.run_worker(), ["failed", "cancelled"])
        self.transport.assert_not_called()
        self.assertEqual(self.receipts(), [])

    def test_cancel_before_worker(self):
        self.start()
        queue31.stop(11)
        self.assertEqual(self.run_worker(), ["cancelled", "cancelled"])
        self.transport.assert_not_called()
        self.assertFalse(self.receipts())

    def test_cancellation_in_flight_keeps_first_response_only(self):
        self.start()
        self.conn.request.side_effect = lambda *args, **kwargs: queue31.stop(11)
        self.assertEqual(self.run_worker(), ["done", "cancelled"])
        self.transport.assert_called_once()
        self.assertEqual(len(self.receipts()), 1)

    def test_denied_and_rate_limited_batches_stop(self):
        for code in (401, 402, 403, 429):
            with self.subTest(code=code):
                self.worker.reset_mock()
                self.transport.reset_mock()
                self.response.status = code
                self.start()
                self.assertEqual(self.run_worker(), ["failed", "cancelled"])
                self.conn.close.assert_called_once()
                self.assertEqual(self.receipts(), [])

    def test_network_failure_does_not_overwrite_previous_receipt(self):
        layers.provider(
            self.db, server.audit, dict(**self.keys[0], via="web", confirmed=True, state="detected")
        )
        before = self.receipts()
        self.conn.getresponse.side_effect = TimeoutError("local mock timeout")
        self.start()
        self.assertEqual(self.run_worker(), ["failed", "cancelled"])
        self.assertEqual(self.receipts(), before)
        self.conn.close.assert_called_once()

    def test_bad_or_ambiguous_response_is_never_negative(self):
        for data in [
            b"broken",
            b'{"results":[]}',
            b'{"results":[{"type":"synthid","outcome":"not_detected"},{"type":"synthid","outcome":"detected"}]}',
            b'{"results":[{"type":"other","outcome":"detected"}]}',
            b'{"results":[{"type":"synthid","outcome":"unknown"}]}',
        ]:
            with self.subTest(body=data):
                self.worker.reset_mock()
                self.response.read.return_value = data
                self.start(files=self.keys[:1])
                self.assertEqual(self.run_worker(), ["failed"])
                self.assertEqual(self.receipts(), [])

    def test_consent_token_and_negative_receipt(self):
        for consent in (None, "true", False, 1):
            with self.assertRaises(ValueError):
                layers.provider(
                    self.db, server.audit, dict(**self.keys[0], via="api", consent=consent)
                )
        self.transport.assert_not_called()
        self.response.read.return_value = (
            b'{"results":[{"type":"synthid","outcome":"not_detected"}]}'
        )
        self.start(files=self.keys[:1])
        self.assertEqual(self.run_worker(), ["done"])
        self.assertEqual(self.receipts()[0]["state"], "not_detected")


if __name__ == "__main__":
    unittest.main()
