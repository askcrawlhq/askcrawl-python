import csv
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock

from askcrawl import AskCrawlError, BatchError
from askcrawl.sources import post_ref, sources


class Sources(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.path = self.root / "sources.csv"
        self.path.write_text('\ufeffprompt,engine,answer_id,use,url\n'
                             '"A,\nB",doubao.app,1,listed,https://www.iesdouyin.com/share/video/7673427732574915903\n'
                             '"A,\nB",doubao.app,1,used,https://douyin.com/video/7673427732574915903?t=1\n'
                             'C,doubao.web,2,unknown,https://douyin.com/video/7673427732574915903\n'
                             'D,kimi.web,3,listed,https://douyin.com/video/7673427732574915903\n'
                             'C,kimi.web,4,unknown,https://mp.weixin.qq.com/s/abcdef012345\n'
                             'D,kimi.web,5,unknown,https://v.douyin.com/abc', encoding="utf8")
        self.api = Mock(api_key="test")
        self.api.catalog.return_value = {"capabilities": [{"id": "posts.details.get", "price": {"sites": {"douyin": "0.003", "wechat": "0.03"}}}]}
        self.api.account.return_value = {"key": {"id": "a"}}
        self.ok = {"data": {"item": {"author": {"name": "=name", "id": "private"}, "metrics": {"likes": 0}}}, "meta": {"billing": {"amount": "0.003"}}}

    def go(self, cap=None):
        out = io.StringIO()
        with redirect_stdout(out):
            sources(self.api, str(self.root), cap)
        return out.getvalue()

    def test_prices_and_counts(self):
        self.assertIn("$0.033", self.go())
        with self.assertRaises(BatchError):
            self.go("0.0329")
        self.api.call.assert_not_called()
        self.api.account.assert_not_called()
        self.assertFalse((self.root / "posts.csv").exists())
        self.api.call.side_effect = [self.ok, AskCrawlError(404, {"code": "not_found", "message": "No post", "charged": False})]
        self.go("0.033")
        self.go("0.033")
        self.assertEqual(self.api.call.call_count, 2)
        self.assertEqual(self.api.call.call_args_list[0].kwargs["max_price"], "0.003")
        with (self.root / "posts.csv").open(encoding="utf-8-sig", newline="") as handle:
            row, missing, short = csv.DictReader(handle)
        self.assertEqual([row[k] for k in ("ai_count", "answer_count", "used", "listed_only", "unknown")], ["2", "3", "1", "1", "1"])
        self.assertEqual([row[k] for k in ("likes", "favorites", "author", "prompts")], ["0", "", "'=name", "A,\nB\nC\nD"])
        self.assertEqual([missing[k] for k in ("used", "listed_only", "unknown")], ["", "", "1"])
        self.assertIn("not_found", missing["reason"])
        self.assertIn("Expand", short["reason"])
        self.assertNotIn("private", (self.root / "posts.progress.json").read_text("utf8"))

    def test_existing_lock_preserves_other_run(self):
        lock = self.root / "posts.lock"
        lock.write_text(str(os.getpid()))
        with self.assertRaisesRegex(BatchError, "Already running"):
            self.go("1")
        self.api.call.assert_not_called()
        self.assertTrue(lock.exists())

    def test_lost_reply_and_expired_receipt(self):
        self.api.call.side_effect = [ConnectionError(), self.ok]
        with self.assertRaises(ConnectionError):
            self.go("1")
        key = self.api.call.call_args.kwargs["idempotency_key"]
        self.api.account.return_value = {"key": {"id": "b"}}
        with self.assertRaises(BatchError):
            self.go("1")
        self.api.account.return_value = {"key": {"id": "a"}}
        self.api.request.return_value = {"data": {"state": "expired", "request_id": "original", "charged": "0.003"}}
        self.go("1")
        self.assertEqual(self.api.request.call_args.kwargs["query"], {"idempotency_key": key})
        self.assertIn("expired (original)", (self.root / "posts.csv").read_text("utf8"))
        self.assertEqual(self.api.call.call_count, 2)

    def test_one_column_and_pending_key(self):
        self.path.write_text("网址\nhttps://douyin.com/video/7673427732574915903\n", encoding="utf8")
        self.api.call.side_effect = [TimeoutError(), self.ok]
        with self.assertRaises(TimeoutError):
            self.go("1")
        self.api.request.return_value = {"data": {"state": "free"}}
        self.go("1")
        self.assertEqual(*self.api.call.call_args_list)
        with (self.root / "posts.csv").open(encoding="utf-8-sig") as handle:
            self.assertEqual(next(csv.DictReader(handle))["answer_count"], "")
        self.assertEqual(len(json.loads((self.root / "posts.progress.json").read_text("utf8"))), 1)
        self.assertEqual(post_ref("https://redd.it/Aa0123"), post_ref("https://reddit.com/r/test/comments/aa0123"))
        self.assertIsNone(post_ref("https://douyin.com.invalid/video/7673427732574915903"))
