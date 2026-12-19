"""默认用合成 SDK 状态校验解释逻辑。显式传入 YZ_C2PA_TEST_DIR 才读取本地实测图。"""
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import credentials as cert


def scenario(action="c2pa.created", source="trainedAlgorithmicMedia"):
    record = {"action": action, "digitalSourceType": cert._IPTC[0] + source,
              "softwareAgent": {"name": "Fixture", "version": "1"}}
    manifest = {"assertions": [{"label": "c2pa.actions.v2", "data": {"actions": [record]}}],
                "signature_info": {"common_name": "Fixture signer"}}
    success = ["claimSignature.validated", "signingCredential.trusted", "assertion.dataHash.match"]
    return {"active_manifest": "demo", "manifests": {"demo": manifest},
            "validation_state": "Trusted", "validation_results": {"activeManifest": {
                "failure": [], "informational": [], "success": [{"code": k} for k in success]}}}


class CredentialsTests(unittest.TestCase):
    def test_action_and_source_are_both_required(self):
        cases = (("c2pa.created", "trainedAlgorithmicMedia", "generated"),
                 ("c2pa.edited", "trainedAlgorithmicMedia", "edited"),
                 ("c2pa.placed", "compositeWithTrainedAlgorithmicMedia", "edited"),
                 ("c2pa.edited", "humanEdits", "other"),
                 ("c2pa.created", "digitalCapture", "other"),
                 ("c2pa.converted", "trainedAlgorithmicMedia", "other"))
        for action, source, expected in cases:
            r = cert._interpret(scenario(action, source), "Trusted", True)
            self.assertEqual(r["creation"], expected)
            self.assertEqual((r["tool"], r["tool_version"]), ("Fixture", "1"))
        report = scenario()
        event = report["manifests"]["demo"]["assertions"][0]["data"]["actions"][0]
        event["digitalSourceType"] = "https://example.invalid/trainedAlgorithmicMedia"
        self.assertEqual(cert._interpret(report, "Trusted", True)["creation"], "other")

    def test_time_is_distinct_from_signer(self):
        report = scenario()
        check = lambda: cert._interpret(report, "Trusted", True)
        validation = report["validation_results"]["activeManifest"]
        validation["success"].append({"code": "timeStamp.validated"})
        self.assertIsNone(check()["timestamp_trusted"])
        validation["informational"].append({"code": "timeStamp.untrusted"})
        self.assertEqual(check()["state"], "trusted")
        self.assertIs(check()["timestamp_trusted"], False)
        validation["informational"] = []
        validation["success"].append({"code": "timeStamp.trusted"})
        self.assertIs(check()["timestamp_trusted"], True)

    def test_do_not_promote_incomplete_claims(self):
        for i in range(3):
            report = scenario()
            report["validation_results"]["activeManifest"]["success"].pop(i)
            self.assertEqual(cert._interpret(report, "Trusted", True)["state"], "invalid")
        self.assertEqual(cert._interpret(scenario(), "Trusted", False)["state"], "error")
        report = scenario()
        report["validation_results"]["activeManifest"]["failure"] = [{"code": "assertion.dataHash.mismatch"}]
        result = cert._interpret(report, "Trusted", True)
        self.assertEqual((result["state"], result["creation"]), ("invalid", "unknown"))

    def test_fail_closed_for_bad_setup(self):
        for data in (b"", b"<html>not pem</html>", b"x" * (cert.MAX_PEM + 1),
                     b"-----BEGIN CERTIFICATE-----\nAA==\n-----END CERTIFICATE-----\n" * 34):
            with self.assertRaises(ValueError):
                cert.validated_roots(data)
        with patch.dict(os.environ, {"YZ_C2PA_ROOTS": ""}):
            self.assertEqual(cert.detect("missing")["state"], "unavailable")

    def test_network_and_verification_policy(self):
        settings = cert._settings("example")
        self.assertEqual(settings["core"]["allowed_network_hosts"], [])
        self.assertFalse(settings["core"]["allow_redirects"])
        self.assertFalse(settings["core"]["decode_identity_assertions"])
        for k in ("remote_manifest_fetch", "ocsp_fetch", "ocsp_fetch_should_override"):
            self.assertFalse(settings["verify"][k])
        for k in ("verify_after_reading", "verify_trust", "verify_timestamp_trust"):
            self.assertTrue(settings["verify"][k])
        self.assertEqual(settings["trust"], {"trust_anchors": "example"})


@unittest.skipUnless(os.environ.get("YZ_C2PA_TEST_DIR"), "未指定本地四件图稿，跳过真图验签")
class RealImages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = sorted(p for p in Path(os.environ["YZ_C2PA_TEST_DIR"]).iterdir()
                           if p.suffix.lower() in (".jpg", ".png", ".jpeg"))

    def test_png_with_claim_and_jpeg_without(self):
        self.assertEqual(len(self.files), 4)
        for i, path in enumerate(self.files):
            initial = hashlib.sha256(path.read_bytes()).digest()
            out = cert.detect(path)
            if i in (0, 2):
                self.assertEqual((out["state"], out["creation"]), ("trusted", "generated"))
                self.assertEqual(out["signer"], "OpenAI Media Service")
                self.assertEqual(out["tool"], "ChatGPT")
                self.assertEqual(out["tool_version"], "gpt-image")
                self.assertIs(out["timestamp_trusted"], False)
            else:
                self.assertEqual(out["state"], "not_found")
                self.assertEqual(out["creation"], "unknown")
            self.assertEqual(initial, hashlib.sha256(path.read_bytes()).digest())

    def test_stricter_empty_store_is_not_trusted(self):
        import c2pa
        settings = cert._settings("")
        settings["trust"] = {}  # 此单项测试不加载任何信任锚。应用中不使用此配置。
        with c2pa.Context.from_dict(settings) as context, self.files[0].open("rb") as stream:
            with c2pa.Reader("image/png", stream, context=context) as reader:
                out = cert._interpret(json.loads(reader.json()), reader.get_validation_state(),
                                      reader.is_embedded())
        self.assertEqual((out["state"], out["creation"]), ("untrusted", "unknown"))

    def test_in_memory_change_invalidates_file_binding(self):
        # 在单次测试的内存副本上插入普通注释，验证文件绑定。原图不写入，凭证不移除。
        data = self.files[0].read_bytes()
        text = b"tEXtComment\0integrity test"
        block = struct.pack(">I", len(text) - 4) + text + struct.pack(">I", zlib.crc32(text))
        altered = data[:33] + block + data[33:]
        sdk, context = cert._engine()
        with context, io.BytesIO(altered) as stream:
            with sdk.Reader("image/png", stream, context=context) as reader:
                out = cert._interpret(json.loads(reader.json()), reader.get_validation_state(),
                                      reader.is_embedded())
        self.assertEqual(out["state"], "invalid")
        self.assertIn("assertion.dataHash.mismatch", out["codes"])
        self.assertEqual(out["creation"], "unknown")
        self.assertEqual(self.files[0].read_bytes(), data)

    def test_wrong_snapshot_raises_and_missing_file_is_not_negative(self):
        pem = Path(os.environ["YZ_C2PA_ROOTS"]).read_bytes()
        self.assertEqual(cert.validated_roots(pem).count("BEGIN CERTIFICATE"), 34)
        with self.assertRaises(ValueError):
            cert.validated_roots(pem + b"\n")
        self.assertEqual(cert.detect(self.files[0].with_suffix(".missing"))["state"], "error")


if __name__ == "__main__":
    unittest.main()
