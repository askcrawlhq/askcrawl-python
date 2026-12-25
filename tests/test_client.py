"""Offline tests: a local HTTP server stands in for the API. Run with `python -m unittest`."""

import base64
import hashlib
import hmac
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from askcrawl import AskCrawl, AskCrawlError, WebhookError, verify_webhook

SEEN = []
SCRIPT = {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _reply(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length)) if length else None
        SEEN.append({"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body})
        key = f"{self.command} {self.path.split('?')[0]}"
        replies = SCRIPT[key]
        status, payload = replies.pop(0) if len(replies) > 1 else replies[0]
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = _reply
    do_POST = _reply
    do_PATCH = _reply
    do_DELETE = _reply


class ClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.client = AskCrawl("ac_test", base_url=f"http://127.0.0.1:{cls.server.server_port}", max_retries=2)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        SEEN.clear()
        SCRIPT.clear()

    def test_ask_sends_ceiling_and_idempotency_key(self):
        SCRIPT["POST /v1/answers"] = [(202, {"code": "ok", "data": {"item": {"id": "j1"}}})]
        job = self.client.ask(["q"], ["chatgpt.web"], samples=2, max_price="0.01", idempotency_key="k1", tags=["t"])
        self.assertEqual(job["id"], "j1")
        sent = SEEN[0]
        self.assertEqual(sent["headers"]["Idempotency-Key"], "k1")
        self.assertEqual(sent["headers"]["X-Max-Price"], "0.01")
        self.assertEqual(sent["headers"]["Authorization"], "Bearer ac_test")
        self.assertEqual(sent["body"], {"prompts": ["q"], "engines": ["chatgpt.web"], "samples": 2, "tags": ["t"]})

    def test_key_with_line_break(self):
        self.assertEqual(AskCrawl(api_key=" ac_FAKEfake\n").api_key, "ac_FAKEfake")
        for bad in ("ac_FAKE\nfake", "ac_FAKE fake", "ac_FAKE\u200bfake"):
            with self.assertRaises(ValueError) as caught:
                AskCrawl(api_key=bad)
            self.assertIn("The API key contains", str(caught.exception))
            self.assertNotIn("FAKE", str(caught.exception))
        with self.assertRaisesRegex(ValueError, "Pass api_key"):
            AskCrawl(api_key=" \n")

    def test_ask_requires_max_price(self):
        with self.assertRaises(TypeError):
            self.client.ask(["q"], ["chatgpt.web"])  # type: ignore[call-arg]

    def test_answers_follows_pages(self):
        SCRIPT["GET /v1/answers"] = [
            (200, {"code": "ok", "data": {"items": [{"id": "a1"}]}, "page": {"next_cursor": "c2"}}),
            (200, {"code": "ok", "data": {"items": [{"id": "a2"}]}, "page": {"next_cursor": None}}),
        ]
        self.assertEqual([a["id"] for a in self.client.answers("j1")], ["a1", "a2"])
        self.assertIn("cursor=c2", SEEN[1]["path"])
        self.assertNotIn("cursor", SEEN[0]["path"])

    def test_check_citations_reads_every_page(self):
        def page(answers, matches, cursor):
            return (200, {"code": "ok", "data": {"item": {"rows": [{"status": "used"}], "total_matches": 3, "answers": [{"answer_id": a} for a in answers], "matches": matches}}, "page": {"next_cursor": cursor}})
        SCRIPT["POST /v1/reports/citations"] = [page(["a1", "a2"], [1, 2], "c2"), page(["a2"], [3], None)]
        report = self.client.check_citations("j1", "https://x.com/a")
        self.assertEqual(([a["answer_id"] for a in report["answers"]], report["matches"], len(report["rows"])), (["a1", "a2"], [1, 2, 3], 1))
        self.assertEqual((SEEN[0]["body"], SEEN[1]["body"]["cursor"]), ({"job_ids": ["j1"], "urls": ["https://x.com/a"], "limit": 1000}, "c2"))
        SCRIPT["POST /v1/reports/citations"] = [page([], [], None)]
        self.client.check_citations(["j1"], [{"title": "A title"}, {"url": "https://x.com/a", "title": "B"}])
        self.assertEqual(SEEN[2]["body"]["urls"], [{"title": "A title"}, {"url": "https://x.com/a", "title": "B"}])

    def test_error_is_raised_with_details(self):
        SCRIPT["POST /v1/answers/quote"] = [(400, {"code": "invalid_params", "message": "bad", "charged": False, "docs_url": "https://x"})]
        with self.assertRaises(AskCrawlError) as caught:
            self.client.quote(["q"], ["nope"])
        self.assertEqual(caught.exception.code, "invalid_params")
        self.assertFalse(caught.exception.charged)
        self.assertEqual(len(SEEN), 1)

    def test_settlement_unknown_is_retried_with_the_same_key(self):
        SCRIPT["POST /v1/answers"] = [
            (500, {"code": "settlement_unknown", "message": "later", "charged": None, "retry": "same_key", "retry_after_seconds": 0.01}),
            (202, {"code": "ok", "data": {"item": {"id": "j1"}}}),
        ]
        self.client.ask(["q"], ["chatgpt.web"], max_price=1)
        self.assertEqual(len(SEEN), 2)
        self.assertEqual(SEEN[0]["headers"]["Idempotency-Key"], SEEN[1]["headers"]["Idempotency-Key"])

    def test_free_quote_is_retried_when_the_api_says_so(self):
        SCRIPT["POST /v1/answers/quote"] = [(503, {"code": "overloaded", "message": "busy", "retry": "yes", "retry_after_seconds": 0.01}), (200, {"code": "ok", "data": {"item": {"answers": 1}}})]
        self.assertEqual(self.client.quote(["q"], ["chatgpt.web"])["answers"], 1)
        self.assertEqual(len(SEEN), 2)

    def test_charged_post_without_key_is_not_retried(self):
        SCRIPT["POST /v1/links/targets/list"] = [(503, {"code": "overloaded", "message": "busy", "retry": "yes", "retry_after_seconds": 0.01})]
        with self.assertRaises(AskCrawlError):
            self.client.request("POST", "/v1/links/targets/list", body={})
        self.assertEqual(len(SEEN), 1)

    def test_same_key_error_is_not_retried_without_a_key(self):
        SCRIPT["GET /v1/jobs/j9"] = [(500, {"code": "settlement_unknown", "message": "later", "retry": "same_key", "retry_after_seconds": 0.01})]
        with self.assertRaises(AskCrawlError):
            self.client.job("j9")
        self.assertEqual(len(SEEN), 1)

    def test_wait_stops_when_nothing_is_pending(self):
        SCRIPT["GET /v1/jobs/j1"] = [
            (200, {"code": "ok", "data": {"item": {"counts": {"pending": 1}, "retry_after_seconds": 0.01}}}),
            (200, {"code": "ok", "data": {"item": {"counts": {"pending": 0}}}}),
        ]
        self.assertEqual(self.client.wait("j1")["counts"]["pending"], 0)
        self.assertEqual(len(SEEN), 2)

    def test_visibility_omits_unset_fields(self):
        SCRIPT["POST /v1/reports/visibility"] = [(200, {"code": "ok", "data": {"item": {"rows": []}}})]
        self.client.visibility(["j1"], brand="Acme")
        self.assertEqual(SEEN[0]["body"], {"job_ids": ["j1"], "brand": "Acme"})

    def test_call_passes_query_and_returns_meta(self):
        SCRIPT["GET /v1/serp/google/search"] = [(200, {"code": "ok", "data": {"item": {}}, "warnings": [], "meta": {"charged": "0.001"}})]
        out = self.client.call("/v1/serp/google/search", {"query": "best crm"}, max_price="0.01")
        self.assertEqual(out["meta"]["charged"], "0.001")
        self.assertIn("query=best+crm", SEEN[0]["path"])
        self.assertEqual(SEEN[0]["headers"]["X-Max-Price"], "0.01")


    def test_monitors(self):
        SCRIPT["POST /v1/monitors"] = [(200, {"code": "ok", "data": {"item": {"id": "m1"}}})]
        SCRIPT["GET /v1/monitors"] = [(200, {"code": "ok", "data": {"items": [{"id": "m2"}]}, "page": {"next_cursor": "c1"}}), (200, {"code": "ok", "data": {"items": [{"id": "m1"}]}, "page": {"next_cursor": None}})]
        SCRIPT["PATCH /v1/monitors/m1"] = [(200, {"code": "ok", "data": {"item": {"id": "m1", "state": "paused"}}})]
        SCRIPT["DELETE /v1/monitors/m1"] = [(200, {"code": "ok", "data": {"item": {"id": "m1", "state": "deleted"}}})]
        SCRIPT["POST /v1/monitors/m1/run"] = [(202, {"code": "ok", "data": {"item": {"id": "r1"}}})]
        made = self.client.create_monitor({"name": "n", "prompts": ["q"], "engines": ["deepseek.api"], "brands": [{"brand": "Acme"}], "max_charge_per_month": "1"})
        self.assertEqual(made["id"], "m1")
        self.assertEqual(SEEN[0]["body"]["max_charge_per_month"], "1")
        self.assertEqual([m["id"] for m in self.client.monitors()], ["m2", "m1"])
        self.assertIn("cursor=c1", SEEN[2]["path"])
        self.assertEqual(self.client.update_monitor("m1", {"state": "paused"})["state"], "paused")
        self.assertEqual(SEEN[3]["body"], {"state": "paused"})
        self.assertEqual(self.client.delete_monitor("m1")["state"], "deleted")
        self.assertEqual(SEEN[4]["method"], "DELETE")
        self.client.run_monitor("m1", idempotency_key="k1")
        self.assertEqual(SEEN[5]["headers"]["Idempotency-Key"], "k1")

    def test_ask_sends_webhook_url_and_wait(self):
        SCRIPT["POST /v1/answers"] = [(202, {"code": "ok", "data": {"item": {"id": "j1"}}})]
        self.client.ask(["q"], ["deepseek.api"], max_price="0.01", webhook_url="https://example.com/hook", wait=30)
        self.assertEqual(SEEN[0]["body"]["webhook_url"], "https://example.com/hook")
        self.assertEqual(SEEN[0]["body"]["wait"], 30)

    def test_ask_without_options_sends_neither(self):
        SCRIPT["POST /v1/answers"] = [(202, {"code": "ok", "data": {"item": {"id": "j1"}}})]
        self.client.ask(["q"], ["deepseek.api"], max_price="0.01")
        self.assertNotIn("webhook_url", SEEN[0]["body"])
        self.assertNotIn("wait", SEEN[0]["body"])


SECRET = "whsec_" + base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()


def signed(body, *, secret=SECRET, msg_id="evt_1", at=None):
    at = str(int(time.time()) if at is None else at)
    key = base64.b64decode(secret[len("whsec_"):])
    sig = base64.b64encode(hmac.new(key, f"{msg_id}.{at}.{body}".encode(), hashlib.sha256).digest()).decode()
    return {"Webhook-Id": msg_id, "Webhook-Timestamp": at, "Webhook-Signature": f"v1,{sig}"}


class WebhookTest(unittest.TestCase):
    body = '{"id":"evt_1","type":"job.completed","data":{"job":{"id":"j1"}}}'

    def test_valid_signature_returns_the_event(self):
        event = verify_webhook(SECRET, signed(self.body), self.body.encode())
        self.assertEqual(event["type"], "job.completed")

    def test_wrong_signature_is_refused(self):
        other = "whsec_" + base64.b64encode(b"another-secret-another-secret-00").decode()
        with self.assertRaises(WebhookError):
            verify_webhook(SECRET, signed(self.body, secret=other), self.body)

    def test_changed_body_is_refused(self):
        with self.assertRaises(WebhookError):
            verify_webhook(SECRET, signed(self.body), self.body.replace("j1", "j2"))

    def test_old_timestamp_is_refused(self):
        with self.assertRaises(WebhookError):
            verify_webhook(SECRET, signed(self.body, at=int(time.time()) - 301), self.body)

    def test_any_of_several_signatures_is_enough(self):
        headers = signed(self.body)
        headers["Webhook-Signature"] = "v1,bm90LWl0 " + headers["Webhook-Signature"]
        self.assertEqual(verify_webhook(SECRET, headers, self.body)["id"], "evt_1")

    def test_missing_headers_are_refused(self):
        with self.assertRaises(WebhookError):
            verify_webhook(SECRET, {}, self.body)

    def test_secret_that_is_empty_cut_short_or_not_whsec_is_a_config_error(self):
        short = "whsec_" + base64.b64encode(b"x" * 16).decode()
        for secret in ["", "whsec_", SECRET[:-5], SECRET[len("whsec_"):], short, SECRET + "x"]:
            with self.assertRaises(ValueError, msg=secret):
                verify_webhook(secret, signed(self.body), self.body)


class RunMergeTest(unittest.TestCase):
    def test_recommendations_merges_limited_across_multiple_jobs(self):
        from askcrawl.run import Run

        class StubClient:
            def recommendations(self, job_id, answer_ids=None):
                if answer_ids is not None:
                    return {"summary": []}
                by_job = {
                    "j1": [{"name": "Acme", "variants": ["Acme"], "count": 2, "limited": 1, "engines": ["chatgpt.web"], "prompts": ["q1"], "answer_ids": ["a1", "a2"]}],
                    "j2": [{"name": "acme", "variants": ["Acme Co"], "count": 3, "limited": 2, "engines": ["doubao.app"], "prompts": ["q2"], "answer_ids": ["a3"]}],
                }
                return {"summary": by_job[job_id]}

        run = Run(StubClient(), [{"id": "j1"}, {"id": "j2"}], [{"id": "a1", "job_id": "j1", "status": "answered"}, {"id": "a3", "job_id": "j2", "status": "answered"}], None, False)
        rows = run.recommendations()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["count"], 5)
        self.assertEqual(rows[0]["limited"], 3)
        self.assertEqual(rows[0]["engines"], ["chatgpt.web", "doubao.app"])


if __name__ == "__main__":
    unittest.main()
