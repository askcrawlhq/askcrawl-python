"""Offline tests: a local HTTP server stands in for the API. Run with `python -m unittest`."""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from askcrawl import AskCrawl, AskCrawlError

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


if __name__ == "__main__":
    unittest.main()
