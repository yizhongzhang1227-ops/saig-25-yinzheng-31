"""Synthetic prompts only. No model, image or personal credentials required."""
import json
import os
import unittest
from unittest.mock import patch
import guide_next as guide


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.question = {"topic": "label", "stage": "ready"}
        context = patch.dict(os.environ, {}, clear=True)
        context.start()
        self.addCleanup(context.stop)
        guide.CALLS.clear()
        self.addCleanup(guide.CALLS.clear)

    def test_reject_extra_fields_and_raw_questions(self):
        with patch.object(guide, "complete") as call:
            for invalid in (
                {}, [], {"topic": "raw", "stage": "ready"},
                dict(self.question, photo="image"),
                dict(self.question, question="PRIVATE"),
                dict(self.question, stage=["ready"]),
                dict(self.question, metadata={"id": 12}),
            ):
                with self.assertRaises(ValueError):
                    guide.recommend(invalid)
            call.assert_not_called()

    def test_send_only_codes_and_return_only_local_text(self):
        with patch.object(guide, "route", return_value="api"), patch.object(
            guide, "complete", return_value='{"next":"measure"}'
        ) as call:
            result = guide.recommend(self.question)
            self.assertEqual(result, {"mode": "model", "step": guide.ACTIONS["measure"]})
            payload = call.call_args.args[0]
            self.assertEqual(payload["model"], "deepseek-v4.1-flash-1214")
            self.assertEqual(json.loads(payload["messages"][1]["content"]), self.question)
            self.assertEqual(len(payload["messages"]), 2)
            self.assertEqual(payload["max_tokens"], 1024)

    def test_incomplete_reply_cannot_be_used_even_if_json_parses(self):
        with patch.dict(os.environ, {"SAIG_API_KEY": "unit-only"}), patch.object(
            guide.urllib.request, "build_opener"
        ) as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps({"model": guide.MODEL, "choices": [{
                "finish_reason": "length", "message": {"content": '{"next":"measure"}'}
            }]}).encode()
            self.assertEqual(guide.recommend(self.question)["mode"], "local")


    def test_invalid_unrelated_and_extra_model_content_never_shown(self):
        with patch.object(guide, "route", return_value="bridge"), patch.object(
            guide, "complete"
        ) as call:
            for response in ("invalid", '{"next":"records"}', '{"next":"measure","text":"invented"}'):
                call.return_value = response
                self.assertEqual(guide.recommend(self.question)["mode"], "local")
            call.side_effect = TimeoutError()
            self.assertEqual(guide.recommend(self.question)["mode"], "local")

    def test_offline_has_priority_and_no_credentials_are_returned(self):
        os.environ.update(SAIG_API_KEY="test-only", YZ_GUIDE_OFFLINE="1")
        self.assertEqual(guide.route(), "local")
        with patch.object(guide, "complete") as call:
            result = guide.recommend(self.question)
            self.assertNotIn("test-only", str(result))
            call.assert_not_called()
        del os.environ["YZ_GUIDE_OFFLINE"]
        self.assertEqual(guide.route(), "api")

    def test_compatible_endpoint_without_a_real_key(self):
        os.environ["SAIG_API_KEY"] = "test-only"
        with patch.object(guide.urllib.request, "build_opener") as build:
            http = build.return_value.open.return_value.__enter__.return_value
            http.read.return_value = json.dumps({
                "model": guide.MODEL, "choices": [{"message": {"content": '{"next":"measure"}'}}]
            }).encode()
            result = guide.recommend(self.question)
            self.assertEqual(result["mode"], "model")
            self.assertNotIn("test-only", str(result))
            req = build.return_value.open.call_args.args[0]
            self.assertTrue(req.full_url.startswith("https://llm.markyin.com/"))
            self.assertNotIn(b"test-only", req.data)
