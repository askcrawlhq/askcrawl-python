"""Offline tests of ``batch`` and ``again``: a small stand-in for the API keeps jobs and a ledger, and can cut the line."""

import csv
import io
import json
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from askcrawl import AskCrawl, AskCrawlError, BatchError
from askcrawl.cli import main

PRICE = 10_000  # Millionths of a dollar per answer.


def usd(micros):
    return f"{micros / 1e6:.6f}".rstrip("0").rstrip(".") or "0"


class FakeApi:
    """Questions say what happens to them: "once" fails the first time, "always" every time, "decline" is refused, "blank" has no answer."""

    def __init__(self):
        self.key = {}
        self.jobs, self.keys, self.quotes, self.log = {}, {}, {}, []
        self.cut, self.page, self.price, self.refuse, self.balance, self.open, self.picks, self.key_id = None, 100, PRICE, {}, 5_000_000, 2_000, {}, "k1"
        self.unread, self.down, self.busy = set(), set(), {}  # Answers whose names cannot be read, jobs whose answers all fail, errors given once.

    @property
    def charged(self):
        return sum(job["charged"] for job in self.jobs.values())

    def count(self, route):
        return sum(each == route for each in self.log)

    def make(self, cells, first=None):
        job_id = f"j{len(self.jobs) + 1}"
        rows = []
        for cell in cells:
            prompt = cell["prompt"]
            status = "failed" if f"j{len(self.jobs) + 1}" in self.down or "always" in prompt or ("once" in prompt and first is None) else "refused" if "decline" in prompt else "no_answer" if "blank" in prompt else "answered"
            good = status == "answered"
            rows.append({**cell, "id": f"{job_id}-{cell['position']}", "job_id": job_id, "status": status, "failure_reason": "upstream_failed" if status == "failed" else None,
                         "text": f"{job_id} answers {prompt} #{cell['position']}" if good else None, "search_queries": ["a search"] if good and cell["engine"] == "a.web" else None,
                         "citations": [{"position": n, "url": f"https://example.org/{job_id if n == 1 else 'same'}/{n}?utm_source=x#1", "domain": "example.org", "title": f"Page {n}", "cited": cited} for n, cited in ((1, True), (2, False), (3, None))] if good else None,
                         "evidence": {"captured_at": "2026-12-29T00:00:00Z"}})
        self.jobs[job_id] = {"rows": rows, "first": first, "looks": 0, "retries": [], "charged": sum(PRICE for row in rows if row["status"] != "failed")}
        if first:
            self.jobs[first]["retries"].append(job_id)
        return job_id

    def show(self, job_id):
        job = self.jobs[job_id]
        running = job["looks"] < 1
        counts = {status: 0 if running else sum(row["status"] == status for row in job["rows"]) for status in ("answered", "no_answer", "refused", "failed")}
        return {"id": job_id, "total": len(job["rows"]), "counts": {**counts, "pending": len(job["rows"]) if running else 0}, "max_charge": usd(PRICE * len(job["rows"])), "charged": "0" if running else usd(job["charged"]),
                "retry_after_seconds": 0.001 if running else None, "retry_job_ids": job["retries"], "created_at": "2099-01-01T00:00:00Z"}

    def current(self, job_id):
        rows = {row["position"]: row for row in self.jobs[job_id]["rows"]}
        for retry in self.jobs[job_id]["retries"]:
            rows.update({row["position"]: row for row in self.jobs[retry]["rows"]})
        return [rows[at] for at in sorted(rows)]

    def answer(self, method, path, query, headers, body):
        parts = path.split("/")[2:]
        if parts == ["account"]:
            return 200, {"balance": usd(self.balance - self.charged), "held": "0", "key": {"id": self.key_id, "budget": {"daily": {"remaining": None}}, **self.key}, "jobs": {"open_answers": 0, "max_open_answers": self.open}}
        if parts[-1] == "evidence":
            return 200, {"item": {"screenshot_url": "https://example.org/shot"}}
        if parts == ["answers", "quote"]:
            if body.get("screenshot") and "b.web" in body["engines"]:
                return 400, None, {"code": "parameter_not_supported", "message": "b.web cannot take screenshots", "param": "screenshot", "charged": False}
            total = len(body["prompts"]) * len(body["engines"]) * body["samples"]
            assert len(body["prompts"]) <= 100 and total <= 500
            return 200, {"item": {"answers": total, "max_charge": usd(total * (self.price + (4000 if body.get("screenshot") else 0))), "currency": "USD", "unavailable_engines": []}}
        if parts == ["answers"] and method == "POST":
            key = headers["Idempotency-Key"]
            if key in self.keys:
                assert self.keys[key][1] == body
                return 202, {"item": self.show(self.keys[key][0])}
            cells = [{"prompt": prompt, "prompt_index": at, "engine": engine, "sample": {"index": n, "of": body["samples"]}} for at, prompt in enumerate(body["prompts"], 1) for engine in body["engines"] for n in range(1, body["samples"] + 1)]
            cells = [{**cell, "position": at} for at, cell in enumerate(cells)]
            if float(headers["X-Max-Price"]) * 1e6 < self.price * len(cells) - 0.5:
                return 400, None, {"code": "max_price_exceeded", "message": "Too dear", "charged": False, "retry": "after_fix"}
            self.keys[key] = (self.make(cells), body)
            if body.get("screenshot"):
                for row in self.jobs[self.keys[key][0]]["rows"]:
                    row["evidence"].update(screenshot=True, share_url="https://example.org/share")
                    row["conditions"] = {"actual": {"country": "CN", "region": "广州"}}
            return 202, {"item": self.show(self.keys[key][0])}
        if parts == ["answers"]:
            rows = self.current(query["job_id"]) if query.get("include_retries") else self.jobs[query["job_id"]]["rows"]
            at = int(query.get("cursor") or 0)
            return 200, {"items": rows[at:at + self.page]}, str(at + self.page) if at + self.page < len(rows) else None
        if parts[0] == "jobs" and len(parts) == 2:
            shown = self.show(parts[1])
            self.jobs[parts[1]]["looks"] += 1
            return 200, {"item": shown}
        if parts[2:] == ["retry", "quote"]:
            cells = [{name: row[name] for name in ("prompt", "prompt_index", "engine", "sample", "position")} for row in self.current(parts[1]) if row["status"] == "failed"]
            quote = f"q{len(self.quotes) + 1}"
            self.quotes[quote] = {"cells": cells, "job": None}
            return 200, {"item": {"quote_id": quote if cells else None, "max_charge": usd(PRICE * len(cells))}}
        if parts[2:] == ["retry"]:
            quote = self.quotes[body["quote_id"]]
            quote["job"] = quote["job"] or self.make(quote["cells"], parts[1])
            return 202, {"item": self.show(quote["job"])}
        if parts == ["reports", "recommendations"]:
            rows = self.jobs[body["job_id"]]["rows"]
            run = "first" if int(body["job_id"][1:]) <= self.picks.get("until", 0) else "later"
            pick = lambda row: self.picks.get(run, {}).get(row["prompt"], "Acme")
            names = sorted({pick(row) for row in rows if row["status"] == "answered"})
            return 200, {"item": {"answers": [{"answer_id": row["id"], "names": None if row["id"] in self.unread else [{"name": pick(row), "variants": [pick(row)], "recommended": True}]} for row in rows if row["status"] == "answered"], "summary": [{"name": name, "variants": [name]} for name in names]}}
        if parts == ["reports", "compare"]:
            rate = {"value": 0.5, "sample_size": 2}
            return 200, {"item": {"rows": [{"metric": "mention_rate", "engine": "a.web", "a": rate, "b": rate, "verdict": "not_enough"}, {"metric": "answer_rate", "engine": "a.web", "a": rate, "b": rate, "verdict": "up"}]}}
        raise AssertionError(path)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _reply(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        url, api = urlsplit(self.path), self.server.api
        query = {name: values[0] for name, values in parse_qs(url.query).items()}
        with self.server.lock:
            route = f"{self.command} {'/'.join('ID' if part[:1] == 'j' and part[1:].isdigit() else part for part in url.path.split('/')[2:])}" + (" page 2" if query.get("cursor") else "")
            cut = api.cut == route
            if route in api.busy:
                status, data, cursor = 429, None, [api.busy.pop(route)]
            elif api.cut == f"{route} unseen":  # Lost on the way there.
                cut, status, data, cursor = True, 0, None, []
            else:
                status, data, *cursor = api.answer(self.command, url.path, query, self.headers, body)
            api.log.append(route)
            if route in api.refuse:  # Done, but a resend of it is refused.
                status, data, cursor = 429, None, [api.refuse[route]]
        if cut:  # The work is done, the reply never arrives.
            self.close_connection = True
            self.connection.close()
            return
        payload = json.dumps(cursor[0] if status >= 400 else {"code": "ok", "data": data, "page": {"next_cursor": cursor[0] if cursor else None}}).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = _reply


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


class BatchTest(unittest.TestCase):
    def setUp(self):
        self.api = FakeApi()
        self.server = QuietServer(("127.0.0.1", 0), Handler)
        self.server.api, self.server.lock = self.api, threading.Lock()
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.dir, self.home = tempfile.TemporaryDirectory(), os.getcwd()
        os.chdir(self.dir.name)
        self.lines = []

    def tearDown(self):
        os.chdir(self.home)
        self.dir.cleanup()
        self.server.shutdown()
        self.server.server_close()

    def client(self):
        return AskCrawl("ac_test", base_url=f"http://127.0.0.1:{self.server.server_port}", max_retries=0)

    def batch(self, questions, engines="a.web", samples=1, **options):
        return self.client().batch(questions, engines, samples, on_progress=self.lines.append, **options)

    def table(self, folder, name):
        with open(Path(folder) / name, encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    def save(self, text, name="table.csv", encoding="utf-8"):
        Path(name).write_bytes(text.encode(encoding))
        return name

    def test_without_a_limit_it_only_quotes(self):
        done = self.batch(["one", "two"], ["a.web", "b.web"], 3)
        self.assertEqual((done.submitted, done.planned, done.orders, done.max_charge), (False, 12, 1, "0.12"))
        self.assertIn("--max-spend 0.12", done.summary)
        self.assertEqual((self.api.jobs, os.listdir(".")), ({}, []))

    def test_over_the_limit_nothing_is_submitted(self):
        questions = [f"question {n}" for n in range(150)]
        with self.assertRaisesRegex(BatchError, r"\$1\.5, which is \$0\.0001 over your limit of \$1\.4999\. Nothing was submitted"):
            self.batch(questions, max_spend="1.4999")
        self.api.balance = 1_000_000
        with self.assertRaisesRegex(BatchError, r"can spend \$1 now: \$0\.5 short\. Nothing was submitted"):
            self.batch(questions, max_spend="1.5")
        self.assertEqual((self.api.jobs, os.listdir(".")), ({}, []))

    def test_key_allowance_is_separate_from_wallet_and_never_overrides_max_spend(self):
        self.api.key = {"budget": {"daily": {"remaining": "0.009999"}}}
        with self.assertRaisesRegex(BatchError, r"0\.000001 short.*Top up"):
            self.batch(["one"], max_spend=1)
        self.api.balance = 0
        self.api.key = {"internal_budget": {"role": "local", "status": "active", "remaining": "10"}}
        with self.assertRaisesRegex(BatchError, "over your limit"):
            self.batch(["one"], max_spend="0.009999")
        self.assertEqual(self.batch(["one"], max_spend="0.01").runs_left, 1000)
        self.api.balance = 5_000_000
        self.api.key["internal_budget"] = {"role": "commercial", "status": "active", "remaining": "0.009999"}
        with self.assertRaisesRegex(BatchError, r"0\.000001 short") as error:
            self.batch(["two"], max_spend=1)
        self.assertNotIn("Top up", str(error.exception))
        self.api.key["internal_budget"]["remaining"] = "0.010000"
        self.assertEqual(self.batch(["two"], max_spend=1).runs_left, 1)
        self.assertEqual(self.api.count("POST answers"), 2)

    def test_blocked_or_invalid_allowances_never_fall_back_to_wallet_funds(self):
        active = {"role": "local", "status": "active", "remaining": "1"}
        amounts = [None, 1, True, "", "NaN", "1e2", "-1", "01", "1.0000001", "1\n", "1" * 40]
        for value in [None, [], "1", {}, {"role": "local", "status": "active"}, dict(active, role="other"), dict(active, status="blocked"), dict(active, status="other"),
                      *(dict(active, remaining=amount) for amount in amounts)]:
            self.api.key = {"internal_budget": value}
            with self.assertRaisesRegex(BatchError, "budget is unavailable"):
                self.batch(["one"], max_spend=1)
        self.assertEqual(self.api.count("POST answers"), 0)

    def test_invalid_allowance_stops_partial_batch_and_still_saves_earlier_answers(self):
        questions = [f"question {n}" for n in range(150)]
        self.api.open, self.api.cut = 100, "GET jobs/ID"
        with self.assertRaises(OSError):
            self.batch(questions, max_spend=2)
        self.api.cut, self.api.key = None, {"internal_budget": None}
        with self.assertRaisesRegex(BatchError, "budget is unavailable"):
            self.batch(questions, max_spend=2)
        folder = next(name for name in os.listdir(".") if name.startswith("batch-"))
        self.assertEqual((len(self.table(folder, "answers.csv")), self.api.count("POST answers")), (100, 1))

    def test_blocked_key_fetches_a_prior_job_without_resubmitting_failed_answers(self):
        self.api.cut = "GET jobs/ID"
        with self.assertRaises(OSError):
            self.batch(["one", "once"], max_spend=1)
        self.api.cut = None
        self.api.key = {"internal_budget": {"role": "commercial", "status": "blocked", "remaining": "0"}}
        done = self.batch(["one", "once"], max_spend=1)
        self.assertEqual((len(done.answers), len(done.missing), done.runs_left), (2, 1, None))
        self.api.key["internal_budget"] = None
        self.assertEqual(len(self.batch(["one", "once"], max_spend=1).answers), 2)
        self.assertEqual((self.api.count("POST answers"), self.api.count("POST jobs/ID/retry")), (1, 0))

    def test_splits_within_the_limits_and_continues_from_a_receipt_that_never_arrived(self):
        questions = [f"question {n}" for n in range(180)]
        self.api.cut, self.api.balance = "POST answers", 20_000_000
        with self.assertRaises(OSError):
            self.batch(questions, ["a.web", "b.web"], 3, max_spend=11)
        self.assertEqual(len(self.api.jobs), 1)
        self.api.cut = None
        done = self.batch(questions, ["b.web", "a.web"], 3, max_spend=11)  # The order of the platforms does not matter.
        self.assertEqual([len(job["rows"]) for job in self.api.jobs.values()], [498, 498, 84])
        self.assertEqual((done.charged, self.api.charged, len(done.answers)), ("10.8", 10_800_000, 1080))
        self.assertEqual(len({(each["prompt"], each["engine"], each["sample"]) for each in done.answers}), 1080)
        posts = self.api.count("POST answers")
        again = self.batch(questions, ["a.web", "b.web"], 3, max_spend=11)
        self.assertEqual((again.charged, self.api.count("POST answers"), len(self.api.jobs)), ("10.8", posts, 3))

    def test_waits_for_room_when_too_many_answers_are_open(self):
        self.api.open = 100
        done = self.batch([f"question {n}" for n in range(130)], ["a.web", "b.web"], max_spend=5)
        self.assertEqual(([len(job["rows"]) for job in self.api.jobs.values()], done.charged), ([100, 100, 60], "2.6"))

    def test_continues_after_a_break_while_reading_the_answers(self):
        questions = [f"question {n}" for n in range(150)]
        self.api.page, self.api.cut = 60, "GET answers page 2"
        with self.assertRaises(OSError):
            self.batch(questions, max_spend=2)
        self.api.cut = None
        done = self.batch(questions, max_spend=2)
        self.assertEqual((len(done.answers), done.charged, len(self.api.jobs), self.api.count("POST answers")), (150, "1.5", 2, 2))

    def test_an_edited_table_does_not_quietly_start_a_second_paid_batch(self):
        self.api.cut = "GET jobs/ID"
        with self.assertRaises(OSError):
            self.batch(self.save("prompt\none\ntwo\n"), max_spend=1)
        self.api.cut = None
        first = next(Path(".").glob("table-*"))
        with self.assertRaisesRegex(BatchError, f"paid in full[\\s\\S]*askcrawl batch {first} --max-spend 1"):
            self.batch(self.save("prompt\none\ntwo fixed\n"), max_spend=1)
        self.assertEqual(len(self.api.jobs), 1)
        self.assertEqual(self.batch(str(first), None, max_spend=1).charged, "0.02")
        self.assertEqual(self.batch("table.csv", max_spend=1, out="second").charged, "0.02")
        self.assertEqual(len(self.api.jobs), 2)

    def test_a_job_without_a_receipt_is_not_sent_with_another_key(self):
        self.api.cut = "POST answers"
        with self.assertRaises(OSError):
            self.batch(["one"], max_spend=1)
        self.api.cut, self.api.key_id = None, "k2"
        with self.assertRaisesRegex(BatchError, "another account would pay for it twice"):
            self.batch(["one"], max_spend=1)
        self.assertEqual(len(self.api.jobs), 1)

    def test_one_run_per_folder(self):
        done = self.batch(["fails always"], max_spend=1)
        lock = Path(done.folder) / "lock"
        self.assertFalse(lock.exists())
        lock.write_text(str(os.getppid()))  # A process that is alive.
        with self.assertRaisesRegex(BatchError, "Another process"):
            self.batch(["fails always"], max_spend=1)
        self.assertEqual(len(self.api.jobs), 2)
        lock.write_text("999999999")  # One that was killed.
        self.batch(["fails always"], max_spend=1)
        self.assertEqual((len(self.api.jobs), lock.exists()), (3, False))

    def test_a_lost_folder_keeps_what_was_collected_again(self):
        self.batch(["fine", "fails once"], max_spend=1, out="first")
        done = self.batch(["fine", "fails once"], max_spend=1, out="other")
        self.assertEqual((done.charged, done.missing, len(self.api.jobs)), ("0.02", [], 2))
        self.assertIn("1 of the jobs had run before", done.summary)

    def test_a_retry_that_got_through_but_was_refused_on_resend_is_kept(self):
        self.api.refuse = {"POST jobs/ID/retry": {"code": "rate_limited", "message": "Slow down", "charged": False, "retry": "yes"}}
        done = self.batch(["fine", "fails once"], max_spend=1)
        self.assertEqual((done.charged, done.missing, self.api.charged), ("0.02", [], 20_000))

    def test_a_retry_cut_off_is_picked_up_without_a_limit(self):
        self.api.cut = "POST jobs/ID/retry"
        with self.assertRaises(OSError):
            self.batch(["fine", "fails once"], max_spend=1)
        self.api.cut = None
        done = self.batch(["fine", "fails once"])
        self.assertEqual((done.charged, done.missing), ("0.02", []))

    def test_a_job_lost_on_the_way_is_quoted_afresh_when_the_price_rose(self):
        self.api.cut = "POST answers unseen"
        with self.assertRaises(OSError):
            self.batch(["one"], max_spend=1)
        self.api.cut, self.api.price = None, 2 * PRICE
        with self.assertRaisesRegex(AskCrawlError, "max_price_exceeded"):
            self.batch(["one"], max_spend=1)
        self.assertEqual((self.batch(["one"], max_spend=1).submitted, len(self.api.jobs)), (True, 1))

    def test_a_batch_that_cannot_go_on_hands_over_what_was_paid_for(self):
        questions = [f"question {n}" for n in range(150)]
        self.api.open, self.api.cut = 100, "GET jobs/ID"
        with self.assertRaises(OSError):
            self.batch(questions, max_spend="1.5")
        self.api.cut, self.api.price = None, 2 * PRICE
        with self.assertRaisesRegex(BatchError, r"\$0\.5 over your limit of \$1\.5\. The 1 job\(s\) submitted earlier"):
            self.batch(questions, max_spend="1.5")
        folder = next(Path(".").glob("batch-*"))
        self.assertEqual((len(self.table(folder, "answers.csv")), self.table(folder, "costs.csv")[-1]["charged_usd"], len(self.api.jobs)), (100, "1", 1))
        self.assertEqual((self.batch(questions, max_spend=2).planned, len(self.api.jobs)), (150, 2))

    def test_a_lost_folder_gives_the_same_jobs_back(self):
        self.batch(["one"], max_spend=1, out="first")
        self.assertEqual((self.batch(["one"], max_spend=1, out="other").charged, len(self.api.jobs)), ("0.01", 1))
        self.batch(["one"], max_spend=1, run=2)
        self.assertEqual(len(self.api.jobs), 2)

    def test_repeated_questions_become_extra_runs(self):
        path = self.save("\ufeff题,客户\r\n" + "买哪款？,\r\n" * 120 + '"另一题，带逗号",\r\n')
        done = self.batch(path, samples=2, max_spend=5)
        self.assertIn("有 119 行和前面的题一样，合并成了重复次数：121 行 → 2 道题。", self.lines)
        self.assertEqual([(len(job["rows"]), job["rows"][0]["sample"]["of"]) for job in self.api.jobs.values()], [(100, 100), (100, 100), (40, 40), (2, 2)])
        self.assertEqual([each["sample"] for each in done.answers if each["prompt"] == "买哪款？"], list(range(1, 241)))
        self.assertEqual(done.next["add"]["engine"], "doubao.app")
        self.assertIn("askcrawl batch table.csv --engines doubao.app --samples 2 --max-spend 2.42", done.summary)

    def test_only_failures_are_collected_again(self):
        questions = ["fine", "fails once", "fails always", "decline this", "blank"]
        self.api.cut = "POST jobs/ID/retry"  # The retry was accepted, its receipt lost.
        with self.assertRaises(OSError):
            self.batch(questions, max_spend=1)
        self.api.cut = None
        done = self.batch(questions, max_spend=1)
        self.assertEqual([[row["prompt"] for row in job["rows"]] for job in self.api.jobs.values()], [questions, questions[1:3], questions[2:3]])
        self.assertEqual((done.charged, self.api.charged), ("0.04", 40_000))
        self.assertEqual({(row["prompt"], row["status"], row["charged"]) for row in self.table(done.folder, "missing.csv")}, {("fails always", "failed", "no"), ("decline this", "refused", "yes"), ("blank", "no_answer", "yes")})
        self.batch(questions)  # Without a limit nothing more is spent.
        self.assertEqual(len(self.api.jobs), 3)
        self.batch(questions, max_spend=1)
        self.assertEqual(([row["prompt"] for row in self.api.jobs["j4"]["rows"]], self.api.charged), (["fails always"], 40_000))

    def test_clients_are_billed_apart(self):
        path = self.save("client,prompt\nNorth,shared\nSouth,shared\nNorth,=own\n")
        done = self.batch(path, ["a.web", "b.web"], max_spend=1)
        self.assertEqual(done.charged_by_client, {"North": "0.04", "South": "0.02"})
        self.assertEqual([(row["client"], row["answers"], row["charged_usd"]) for row in self.table(done.folder, "costs.csv")], [("North", "4", "0.04"), ("South", "2", "0.02"), ("TOTAL", "6", "0.06")])
        self.assertEqual({row["prompt"] for row in self.table(done.folder, "answers.csv")}, {"shared", "'=own"})
        sources = self.table(done.folder, "sources.csv")
        self.assertEqual((len(sources), [row["use"] for row in sources[:3]]), (18, ["used", "listed", "unknown"]))
        self.assertEqual({row["engine"] for row in self.table(done.folder, "searches.csv")}, {"a.web"})
        for sent in self.api.keys.values():
            self.assertNotIn("North", json.dumps(sent))  # Client names stay on this computer.

    def test_again_asks_the_same_and_compares(self):
        self.api.picks = {"until": 1, "first": {"one": "Acme", "two": "Acme"}, "later": {"one": "Zenith", "two": "Acme"}}
        with self.assertRaisesRegex(BatchError, "no batch.json"):
            self.client().again("nothing")
        first = self.batch(["one", "two"], samples=2, max_spend="0.5")
        self.assertIn(f"askcrawl again {first.folder} --max-spend 0.04", first.summary)
        self.assertEqual(first.runs_left, 124)
        self.api.cut = "POST answers"
        with self.assertRaises(OSError):
            self.client().again(first.folder)
        self.api.cut = None
        done = self.client().again(first.folder)
        self.assertEqual((done.folder, done.charged, len(self.api.jobs)), (first.folder + "-run-2", "0.04", 2))
        self.assertEqual([(each["prompt"], each["changed"], each["before"], each["after"], each["verdict"]) for each in done.changes], [("one", "yes", "Acme 2/2", "Zenith 2/2", "not_enough"), ("two", "no", "Acme 2/2", "Acme 2/2", "not_enough")])
        self.assertEqual([(row["change"], row["url"], row["before_used"], row["after_used"], row["after_listed"]) for row in self.table(done.folder, "compare-pages.csv") if row["prompt"] == "one"], [
            ("gone", "https://example.org/j1/1", "2", "0", "0"), ("both", "https://example.org/same/2", "0", "0", "2"), ("both", "https://example.org/same/3", "0", "0", "0"), ("new", "https://example.org/j2/1", "0", "2", "0")])
        self.assertEqual({row["verdict"] for row in self.table(done.folder, "compare-names.csv")}, {"not_enough"})
        self.assertIn("too few samples to tell", done.summary)
        self.assertEqual(self.client().again(first.folder).charged, "0.04")  # The same command is not a third round.
        self.assertEqual(len(self.api.jobs), 2)
        self.assertEqual(self.client().again(done.folder).folder, first.folder + "-run-3")

    def test_a_finished_table_in_another_order_or_with_other_clients_is_not_paid_again(self):
        path = self.save("client,prompt\nNorth,one\nSouth,two\n")
        first = self.batch(path, samples=2, max_spend=1).folder
        for text, name in (("client,prompt\nSouth,two\nNorth,one\n", "table.csv"), ("client,prompt\nNord,one\nSouth,two\n", "./table.csv"), ("client,prompt\nNord,one\nSouth,two\n", str(Path("table.csv").resolve()))):
            self.save(text)
            with self.assertRaisesRegex(BatchError, f"finished on [\\s\\S]*paid in full[\\s\\S]*askcrawl batch {first}\n[\\s\\S]*--out"):
                self.batch(name, samples=2, max_spend=1)
        self.assertEqual((len(self.api.jobs), self.api.charged), (2, 40_000))
        # Other platforms or samples, and a new folder on request, are what they say.
        self.assertTrue(self.batch(path, "b.web", 2, max_spend=1).submitted)
        self.assertTrue(self.batch(path, samples=2, max_spend=1, out="second").submitted)
        self.assertEqual(len(self.api.jobs), 6)

    def test_the_same_questions_given_in_code_are_stopped_and_other_questions_are_not(self):
        Path("other").mkdir()
        Path("other/batch.json").write_text('{"group": {}}')  # Some other program's.
        self.batch(["one", "two"], max_spend=1)
        with self.assertRaisesRegex(BatchError, "paid in full"):
            self.batch(["two", "one"], max_spend=1)
        self.batch(["three"], max_spend=1)
        self.assertEqual(len(self.api.jobs), 2)

    def test_a_finished_table_still_collects_what_failed_however_its_path_is_written(self):
        path = self.save("prompt\nfine\nfails always\n")
        self.batch(path, max_spend=1)
        self.batch("./" + path, max_spend=1)
        self.assertEqual([len(job["rows"]) for job in self.api.jobs.values()], [2, 1, 1])

    def test_without_a_limit_a_started_batch_says_what_was_charged_and_hands_it_over(self):
        questions = [f"question {n}" for n in range(150)]
        self.api.open, self.api.cut = 100, "GET jobs/ID"
        with self.assertRaises(OSError):
            self.batch(questions, max_spend=2)
        self.api.cut = None
        done = self.batch(questions)
        self.assertEqual((done.submitted, done.charged, len(done.answers), len(self.api.jobs)), (False, "1", 100, 1))
        self.assertRegex(done.summary, r"1 job\(s\) were submitted earlier and \$1 was charged\.[\s\S]*--max-spend 1\.5")
        self.assertNotIn("Nothing was submitted or charged", done.summary)
        self.assertEqual(len(self.table(done.folder, "answers.csv")), 100)
        self.assertEqual(self.batch(questions, max_spend=2).charged, "1.5")

    def test_failures_left_out_because_of_the_limit_are_said(self):
        with patch.object(self.api, "price", PRICE // 2):  # Quoted while one of the two platforms was down.
            self.api.cut = "GET jobs/ID"
            with self.assertRaises(OSError):
                self.batch(["fine", "fails once"], max_spend="0.015")
        self.api.cut = None
        done = self.batch(["fine", "fails once"], max_spend="0.015")
        self.assertEqual((done.needs_max_spend, len(self.api.jobs)), ("0.02", 1))
        self.assertIn("1 of them were not tried again: with them the batch could cost $0.02, over your limit of $0.015", done.summary)
        done = self.batch(["fine", "fails once"], max_spend="0.02")
        self.assertEqual((done.needs_max_spend, done.missing, done.charged), (None, [], "0.02"))

    def test_a_small_batch_gives_the_same_jobs_on_trial_and_after_paying(self):
        questions = [f"question {n}" for n in range(60)]
        self.api.open = 100
        self.batch(questions, ["a.web", "b.web"], max_spend=5, out="trial")
        self.api.open = 2_000
        done = self.batch(questions, ["a.web", "b.web"], max_spend=5, out="paid")
        self.assertEqual(([len(job["rows"]) for job in self.api.jobs.values()], done.charged, self.api.charged), ([100, 20], "1.2", 1_200_000))

    def test_a_platform_that_returned_nothing_has_no_pages_that_are_gone(self):
        first = self.batch(["one"], ["a.web"], 2, max_spend=1)
        self.api.down = {"j2", "j3"}
        done = self.client().again(first.folder)
        self.assertEqual([(each["changed"], each["pages_used_before"], each["pages_used_after"]) for each in done.changes], [("unknown", None, None)])
        self.assertEqual(self.table(done.folder, "compare-pages.csv"), [])
        self.assertIn("0 gone", done.summary)

    def test_totals_use_the_answers_that_were_read_or_say_why_there_are_none(self):
        first = self.batch(["one"], samples=2, max_spend=1)
        self.api.unread = {"j1-0", "j2-0"}
        done = self.client().again(first.folder)
        self.assertEqual({row["name"] for row in self.table(done.folder, "compare-names.csv")}, {"Acme"})
        self.api.unread |= {"j1-1", "j2-1"}
        done = self.client().again(first.folder)
        self.assertEqual(self.table(done.folder, "compare-names.csv"), [])
        self.assertIn("There are no totals: who the answers recommend could not be read", done.summary)

    def test_a_long_wait_is_announced(self):
        self.api.busy = {"POST answers": {"code": "rate_limited", "message": "Too many failures today", "message_zh": "今天失败太多", "charged": False, "retry": "yes", "retry_after_seconds": 7200}}
        client, slept = self.client(), []
        client.max_retries = 1
        with patch("askcrawl.client.time.sleep", slept.append):
            done = client.batch(["one"], "a.web", max_spend=1, on_progress=self.lines.append)
        self.assertEqual((done.charged, max(slept)), ("0.01", 7200))
        said = [line for line in self.lines if "Too many failures today" in line]
        self.assertEqual(len(said), 1)
        self.assertRegex(said[0], r"has to wait until \d\d-\d\d \d\d:\d\d[\s\S]*nothing is charged twice")
        self.assertIsNone(client._on_wait)

    def test_tables_that_cannot_be_read_say_what_to_do(self):
        for text, encoding, said in (("题\n买哪款", "gbk", "CSV UTF-8"), ("name\nx\n", "utf-8", "column called prompt"), ("prompt\n\n", "utf-8", "no questions")):
            with self.assertRaisesRegex(BatchError, said):
                self.batch(self.save(text, encoding=encoding))
        with self.assertRaisesRegex(BatchError, "No such file"):
            self.batch("absent.csv")

    def test_keys_are_the_same_in_every_client(self):
        self.batch([{"prompt": "敏感肌用什么防晒？", "client": "甲"}, "\ufefftwo “quoted”\n"], ["b.web", "a.web"], 2, max_spend=1, country="US")
        self.assertEqual(list(self.api.keys), KEYS)
        self.assertEqual(next(Path(".").glob("batch-*")).name, FOLDER)

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {"ASKCRAWL_API_KEY": "ac_test", "ASKCRAWL_BASE_URL": f"http://127.0.0.1:{self.server.server_port}"}), redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, err.getvalue()

    def test_cli_options(self):
        path = self.save("prompt\none\n", "my table.csv")
        flags = ["--region", "广东", "--country", "CN", "--screenshot", "--thinking", "--tier", "full", "--archive", "--brand", "Mint", "--screenshot-if-mentioned", "--no-fallback", "--no-partial", "--tag", "week", "--wait", "10"]
        code, err = self.cli("batch", path, "--engines", "a.web,b.web", "--max-spend", "1", *flags)
        self.assertEqual(code, 1)
        self.assertIn("b.web cannot take screenshots (--screenshot)", err)
        self.assertTrue(err.splitlines()[-1].startswith("askcrawl batch 'my table.csv' --engines a.web,b.web"))
        self.assertNotIn("--screenshot", err.splitlines()[-1])
        self.assertIn("--quote", self.cli("ask", "one", "--engine", "b.web", *flags)[1])
        args = ["batch", path, "--engines", "a.web", "--samples", "2", *flags]
        code, err = self.cli(*args)
        self.assertEqual(code, 0)
        self.assertIn("at most $0.028", err)
        self.assertIn("screenshots cost at most $0.008", err)
        self.assertEqual(self.api.jobs, {})
        self.assertEqual(self.cli(*args, "--out", "shots", "--max-spend", "1")[0], 0)
        self.assertIn("Options changed", self.cli("batch", "shots", "--region", "浙江")[1])
        self.assertIn("--out NEW_FOLDER", self.cli("batch", path, "--engines", "a.web", "--samples", "2", "--max-spend", "1")[1])
        self.assertEqual(self.cli("batch", "shots")[0], 0)
        self.assertEqual(self.cli("again", "shots")[0], 0)
        self.assertEqual(self.cli("ask", "one", "--engine", "a.web", "--samples", "2", "--csv", "ask.csv", *flags)[0], 0)
        for folder, name in (("shots", "answers.csv"), (".", "ask.csv")):
            row = self.table(folder, name)[0]
            self.assertEqual([row[k] for k in ("screenshot_url", "share_url", "actual_country", "actual_region")], ["https://example.org/shot", "https://example.org/share", "CN", "广州"])
        self.assertEqual(len(self.api.keys), 3)
        for _, body in self.api.keys.values():
            self.assertEqual(body, dict(prompts=["one"], engines=["a.web"], samples=2, region="广东", country="CN", screenshot=True, thinking=True, tier="full", archive=True, brands=[{"brand": "Mint"}], screenshot_if_mentioned=True, partial=False, fallback=False, tags=["week"], wait=10))

    def test_continue_050(self):
        # 0.5.0 state after the server accepted a job but the receipt was lost.
        key = "batch-fca4ef03b10767b5ef710784fe13c46b82c1dbd8"
        opts = {"region": "广东", "screenshot": True}
        sent = "2026-12-29T07:35:35Z"
        order = dict(client="", prompts=["one"], samples=1, first=1, key=key, max_charge="0.01", sent_at=sent, jobs=[], failed=0, done=False)
        saved = dict(version=1, id="524a9a42e442", run=1, lang="en", source="table.csv", engines=["a.web"], samples=1, options=opts, lines=1, rows=[dict(client="", prompt="one", times=1)], previous=None, max_spend="1", key_id="k1", started_at=sent, finished_at=None, orders=[order])
        Path("prior/raw").mkdir(parents=True)
        Path("prior/batch.json").write_text(json.dumps(saved))
        self.client().ask(["one"], ["a.web"], max_price="0.01", idempotency_key=key, **opts)
        self.assertEqual(self.cli("batch", "prior", "--max-spend", "1")[0], 0)
        self.assertEqual(list(self.api.keys), [key])
        self.assertEqual(self.table("prior", "answers.csv")[0]["actual_region"], "广州")

    def test_command_line(self):
        path, out, err = self.save("prompt\none\n"), io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {"ASKCRAWL_API_KEY": "ac_test", "ASKCRAWL_BASE_URL": f"http://127.0.0.1:{self.server.server_port}"}), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main(["batch", path, "--engines", "a.web, b.web", "--samples", "2"]), 0)
            self.assertIn("Quote only", out.getvalue())
            self.assertEqual(main(["batch", path, "--engines", "a.web,b.web", "--samples", "2", "--max-spend", "0.01"]), 1)
            self.assertIn("Nothing was submitted", err.getvalue())
            self.assertEqual(main(["batch", path, "--engines", "a.web,b.web", "--samples", "2", "--max-spend", "1", "--out", "here"]), 0)
            self.assertEqual(main(["again", "here"]), 0)
        self.assertIn("Compared with last time", out.getvalue())
        self.assertEqual((len(self.api.jobs), self.api.charged), (2, 80_000))


# The same table, platforms and samples give these in Python and in Node.js.
KEYS = ["batch-c1144c31d05cee6981f6793a89af14cdd0c0d7c5", "batch-6d4d64e3ffe4ace64e1bb8e680418680263e0a09"]
FOLDER = "batch-411f04"


if __name__ == "__main__":
    unittest.main()
