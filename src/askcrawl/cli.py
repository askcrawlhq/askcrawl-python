"""``askcrawl ask "question" --engine doubao.app``"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
from decimal import Decimal
from typing import List, Optional

from .client import DEFAULT_BASE_URL, DEMO_KEY, AskCrawl, AskCrawlError, __version__
from .run import Run
from .types import Job

ENGINES = "https://www.askcrawl.com/engines/"
EPILOG = f"""examples:
  askcrawl ask "best crm for small business" --engine chatgpt.web --engine perplexity.web
  askcrawl ask "小户型买什么扫地机器人？" --engine doubao.app --samples 3 --csv answers.csv

Set ASKCRAWL_API_KEY to use your own key: https://www.askcrawl.com/console/keys/?utm_source=askcrawl-python
Without a key, saved sample answers are shown. Platform IDs and prices: {ENGINES}"""


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="askcrawl", description="Ask real AI platforms and get their answers, sources and cost.", epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"askcrawl {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="ask")
    ask = commands.add_parser("ask", help="ask one or more questions", epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("question", nargs="+")
    ask.add_argument("--engine", action="append", required=True, metavar="ID", help="platform to ask, such as chatgpt.web; repeat it for more")
    ask.add_argument("--samples", type=int, default=1, metavar="N", help="times to ask each question on each platform (default 1)")
    ask.add_argument("--max-price", default="1.00", metavar="USD", help="refuse to start if it could cost more (default 1.00)")
    ask.add_argument("--run", type=int, default=1, metavar="N", help="the same command returns the same answers at no extra charge; use 2, 3, ... for a fresh set")
    ask.add_argument("--json", action="store_true", help="print the full answers as JSON")
    ask.add_argument("--csv", metavar="FILE", help="save the answers as a table")
    args = parser.parse_args(argv)

    key = os.environ.get("ASKCRAWL_API_KEY") or DEMO_KEY
    # ASKCRAWL_BASE_URL is for testing against another server.
    try:
        client = AskCrawl(key, source="cli", base_url=os.environ.get("ASKCRAWL_BASE_URL") or DEFAULT_BASE_URL)
    except ValueError as error:
        _note(f"ASKCRAWL_API_KEY: {error}")
        return 2
    request = [args.question, args.engine, args.samples]
    run_key = f"cli-{hashlib.sha256(json.dumps(request, ensure_ascii=False).encode()).hexdigest()[:16]}-run-{args.run}"
    try:
        if key == DEMO_KEY:
            _note("DEMO: ASKCRAWL_API_KEY is not set, so these are saved sample answers to other questions. Nothing was collected or charged.")
        else:
            quote = client.quote(args.question, args.engine, args.samples)
            if Decimal(quote["max_charge"]) <= Decimal(args.max_price):
                _note(f"{quote['answers']} answer(s), at most ${quote['max_charge']}. Waiting; some platforms take minutes.")
        last = [-1]

        def progress(job: Job) -> None:
            if job["counts"]["pending"] != last[0]:
                last[0] = job["counts"]["pending"]
                _note(f"{last[0]} of {job['total']} still running")

        run = client.ask_many(args.question, args.engine, args.samples, max_price=args.max_price, idempotency_key=run_key, on_progress=progress)
    except AskCrawlError as error:
        required = error.payload.get("required")
        _note(f"{error}" + "".join(f"\n  {each}" for each in error.payload.get("problems") or []) + (f"\n  Needs ${required}" if required else "") + ("" if error.charged is None else "\nNothing was charged."))
        return 1
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        _note(f"No reply: {error}\nRun the same command again: it picks up the same job and is not charged twice.")
        return 1
    except KeyboardInterrupt:
        _note("\nStopped. The job goes on: run the same command again to read it. It is not charged twice.")
        return 130

    if args.csv:
        run.to_csv(args.csv)
        _note(f"Saved {len(run)} row(s) to {args.csv}")
    if args.json:
        print(json.dumps({"job_id": run.job_id, "charged": run.charged, "demo": run.demo, "answers": run.answers}, ensure_ascii=False, indent=2))
    elif not args.csv:
        _show(run)
    if not run.demo:
        _note(f"Charged ${run.charged} for job {run.job_id} (submitted {run.jobs[0]['created_at'][:16].replace('T', ' ')} UTC). Same command, same answers, no new charge; add --run {args.run + 1} to ask again.")
    if run.failed:
        _note(f"{len(run.failed)} of {len(run)} answer(s) could not be collected and were not charged.")
    return 0 if len(run.failed) < len(run) else 1


def _show(run: Run) -> None:
    for each in run:
        sample = f" · run {each['sample']['index']} of {each['sample']['of']}" if each["sample"]["of"] > 1 else ""
        print(f"\n## {each['engine']}{sample}\n> {each['prompt']}\n")
        if each["status"] == "failed":
            print(f"[not collected: {each['failure_reason']}; not charged]")
        elif each["status"] != "answered":
            print("[no AI answer appeared]" if each["status"] == "no_answer" else "[the AI declined to answer]")
        else:
            print(each["text"] or each["markdown"])
        sources = each.get("citations") or []
        for title, rows in (
            ("Sources used in the answer", [source for source in sources if source["cited"]]),
            ("Found while searching, not used", [source for source in sources if source["cited"] is False]),
            ("Listed as sources (the platform does not say which were used)", [source for source in sources if source["cited"] is None]),
        ):
            if rows:
                print(f"\n{title}:")
                for source in rows:
                    print(f"- {source['title'] or source['domain']}  {source['url']}")
    print()


def _note(text: str) -> None:
    print(text, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
