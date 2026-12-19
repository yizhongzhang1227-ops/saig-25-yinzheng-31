import base64, os, sys, json, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import server, layers
from test_metadata import PNG, JPEG


class LayerChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p = Path(temp.name)
        (p / "samples").mkdir()
        (p / "samples/a.png").write_bytes(PNG)
        (p / "samples/b.jpg").write_bytes(JPEG)
        patch = mock.patch.multiple(server, DATA=p / "db", ROOT=p, POOL=mock.Mock())
        patch.start()
        self.addCleanup(patch.stop)
        server.init()
        self.item = server.snapshot(1)["items"][0]
        self.params = dict(
            id=self.item["id"],
            digest=self.item["digest"],
            confirmed=True,
            state="detected",
            via="web",
            proof=base64.b64encode(PNG).decode(),
        )

    def post(self, **opts):
        return layers.provider(server.db, server.audit, {**self.params, **opts})

    def test_user_gate(self):
        with mock.patch.object(layers, "request_api", side_effect=AssertionError):
            for val in (False, "true", None, 1):
                with self.assertRaises(ValueError):
                    self.post(via="api", consent=val)
            with self.assertRaises(ValueError):
                self.post(digest="0" * 64)
            with self.assertRaises(ValueError):
                self.post(confirmed=False)
            with self.assertRaises(ValueError):
                self.post(proof="oops-")

    def test_api_schema(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            with self.assertRaises(ValueError):
                self.post(via="api", consent=True)
        for response in [
            {},
            {"results": [{"type": "c2pa", "outcome": "detected"}]},
            {"results": [{"type": "synthid", "outcome": "unknown"}]},
        ]:
            with self.assertRaises(ValueError):
                layers.parse_provider(response)
        test = layers.parse_provider(
            {
                "results": [
                    {"type": "c2pa", "outcome": "detected"},
                    {"type": "synthid", "outcome": "not_detected"},
                ]
            }
        )
        self.assertEqual(test["state"], "not_detected")

    def test_receipt_digest(self):
        self.post()
        first, second = server.snapshot(1)["items"]
        self.assertEqual(first["layers"]["synthid"]["state"], "detected")
        self.assertEqual(second["layers"]["synthid"]["state"], "unchecked")
        self.assertEqual(self.item["ocr"], first["ocr"])
        with server.db() as c:
            server.add(c, 1, "again.png", PNG)
        self.assertEqual(server.snapshot(1)["items"][-1]["layers"]["synthid"]["via"], "web")
        self.post(via="clear")
        self.assertEqual(server.snapshot(1)["items"][0]["layers"]["synthid"]["state"], "unchecked")

    def test_suspicion_cannot_become_attribution(self):
        r = self.item
        r["ocr"]["status"] = "no"
        for score in (0, 1, None):
            a = layers.combine(r, dict(state="ready", model={"score": score}), None)
            self.assertEqual(a["verdict"]["kind"], "unknown")
        a = layers.combine(
            r, dict(state="ready", certificate={"state": "trusted", "creation": "generated"}), None
        )
        self.assertEqual(a["verdict"]["kind"], "generated")
        self.assertTrue(a["verdict"]["alert"])
        a = layers.combine(
            r,
            dict(state="ready", certificate={"state": "untrusted", "creation": "generated"}),
            None,
        )
        self.assertEqual(a["verdict"]["kind"], "unknown")

    def test_existing_unmodified(self):
        with server.db() as c:
            c.execute(
                "UPDATE works SET ocr=?,review='no' WHERE id=1",
                (json.dumps(dict(status="yes", lines=[], matches=[])),),
            )
        with (
            mock.patch.object(server.ocr, "detect", side_effect=AssertionError),
            mock.patch.object(layers, "check", return_value={"state": "ready"}),
        ):
            server.scan(1, False)
        r = server.snapshot(1)["items"][0]
        self.assertEqual((r["ocr"]["status"], r["review"]), ("yes", "no"))
