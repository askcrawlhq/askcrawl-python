"""A whole table of questions in one go: split into jobs, continued after a break, written to a folder, asked again later.

Nothing is paid twice, because:
- every job has a fixed idempotency key, made from the table and saved in ``batch.json`` before anything is sent;
- a job whose number is known is only ever read, never sent again;
- a job that was sent without a reply is sent again with the same key and body, which returns the first job.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import http.client
import io
import json
import os
import re
import shlex
import time
import urllib.error
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from .run import _cell, _money, _EXTRA_COLUMNS, _extra_values, _screenshots
from .types import Answer, Job, Money

if TYPE_CHECKING:
    from .client import AskCrawl, AskCrawlError

MAX_PROMPTS, MAX_SAMPLES, MAX_ANSWERS = 100, 100, 500  # What one job can hold.
SMALL, SMALL_JOB = 200, 100  # A batch this small is split the same way on trial credit as after paying, so a lost folder gives the same keys.
LONG_WAIT = 60  # Seconds. A longer wait is announced.
JUDGEABLE = 30  # Different answers one question needs on each side before its rate means anything.
PROMPT_HEADS, CLIENT_HEADS = ("prompt", "题", "问题"), ("client", "客户")
# Platforms offered as the one to add next, most asked for first.
NEXT_ZH = ("doubao.app", "deepseek.app", "qwen.app", "yuanbao.app", "kimi.app", "baidu.ai_search")
NEXT_EN = ("chatgpt.web", "perplexity.web", "gemini.web", "google.ai_overview", "claude.web")
SPACE = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"  # What the Node.js client trims, so both give one table the same keys.
OFFLINE = (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException)

State = Dict[str, Any]
Order = Dict[str, Any]
Cell = Tuple[str, str, str]  # Client, question, platform.


class BatchError(Exception):
    """The batch was not started or cannot go on. The message says why, and what was submitted."""


@dataclass
class Batch:
    """What a batch did. ``submitted`` is False when this call only quoted: ``answers`` and ``charged`` then hold what earlier calls paid for."""

    folder: str
    submitted: bool
    planned: int
    """How many answers were asked for."""
    orders: int
    """How many jobs they were split into."""
    max_charge: str
    charged: str = "0"
    charged_by_client: Dict[str, str] = field(default_factory=dict)
    answers: List[Dict[str, Any]] = field(default_factory=list)
    """Every answer, with your ``client`` and the ``sample`` number."""
    missing: List[Dict[str, Any]] = field(default_factory=list)
    """Answers that were not collected (not charged), refusals and questions without an AI answer (both charged)."""
    next: Dict[str, Dict[str, str]] = field(default_factory=dict)
    """``again`` and ``add``: a command to copy and the most it can cost, from a free quote."""
    needs_max_spend: Optional[str] = None
    """Set when failed answers were left out because of ``max_spend``: the limit that would cover them."""
    runs_left: Optional[int] = None
    """How many times the key's available amount covers the same batch."""
    changes: List[Dict[str, Any]] = field(default_factory=list)
    """After ``again``: one row per question and platform."""
    summary: str = ""


def run_batch(client: "AskCrawl", questions: Any, engines: Union[str, Sequence[str], None], samples: int, max_spend: Optional[Money], out: Union[str, "os.PathLike[str]", None],
              run: int, on_progress: Optional[Callable[[str], None]], options: Dict[str, Any]) -> Batch:
    path = os.fspath(questions) if isinstance(questions, (str, os.PathLike)) else None
    if path is not None and os.path.isdir(path):
        saved = _load(Path(path))
        if client.source == "cli" and any(saved["options"].get(k) != v for k, v in options.items()):
            raise BatchError("附加项变了，换用原题表和 --out 新文件夹名另开一批。/ Options changed. Start a new batch with the CSV and --out NEW_FOLDER.")
        return _Runner(client, Path(path), saved, max_spend, on_progress).go()
    rows = read_questions(path) if path is not None else _rows(questions)
    wanted = sorted({each.strip() for each in ([engines] if isinstance(engines, str) else engines or []) if each.strip()})
    if not wanted:
        raise BatchError("Name at least one platform in engines, such as doubao.app or chatgpt.web.")
    for name, value in (("samples", samples), ("run", run)):
        if type(value) is not int or value < 1:
            raise BatchError(f"{name} has to be a whole number, 1 or more.")
    plan = _merge(rows, samples)
    batch_id = _digest([[[each["client"], each["prompt"], each["times"]] for each in plan], wanted, options])[:12]
    stem = re.sub(r"[^\w.-]+", "-", Path(path).stem if path else "batch").strip("-") or "batch"
    folder = Path(out) if out is not None else Path(f"{stem}-{batch_id[:6]}" + (f"-run-{run}" if run > 1 else ""))
    state: State = {
        "version": 1, "id": batch_id, "run": run, "lang": "zh" if any(re.search("[\u3400-\u9fff]", each["prompt"]) for each in plan) else "en", "source": path,
        "engines": wanted, "samples": samples, "options": options, "lines": len(rows), "rows": plan, "previous": None, "max_spend": None, "key_id": None, "started_at": None, "finished_at": None, "orders": [],
    }
    if (folder / "batch.json").exists():
        saved = _load(folder)
        if (saved["id"], saved["run"]) != (batch_id, run):
            raise BatchError(_say(state, f"{folder} 里是另一批（题、平台、次数或附加项不一样）。换一个 --out，或者用 askcrawl batch {_quote(str(folder))} 接着跑那一批。",
                                  f"{folder} holds a different batch (other questions, platforms, samples or options). Pick another --out, or continue that one with: askcrawl batch {_quote(str(folder))}"))
        state = saved
    elif out is None:
        # An edited table, another order or another client name is a new batch and would be paid in full, so stop before that happens unnoticed.
        for other, old in _batches():
            if old["run"] != run or not _same_table(old, state) or not any(each["sent_at"] for each in old["orders"]):
                continue
            if client.source == "cli" and path and (old["engines"], old["samples"]) == (wanted, samples) and old["options"] != options:
                raise BatchError(_say(state, f"附加项变了，会算新的一批，重新收费。这次没有提交。接着跑上批用 askcrawl batch {_quote(str(other))}，另开一批加 --out 新文件夹名。",
                                      f"Options changed. This would be a new batch, paid in full. Nothing was submitted. Continue with askcrawl batch {_quote(str(other))} or add --out NEW_FOLDER."))
            if all(each["done"] for each in old["orders"]):
                if (old["engines"], old["samples"], old["options"]) != (wanted, samples, options):
                    continue  # The same table on another platform, for one.
                raise BatchError(_say(state, f"这张表用同样的平台和次数跑过了，{_day(old['finished_at'])} 跑完，结果在 {other}。现在的题、先后或客户名和那次不一样，会算新的一批，全部重新收费，所以先停下，没有提交。\n看那次的结果，或补没采到的：askcrawl batch {_quote(str(other))}\n原样再跑一期：askcrawl again {_quote(str(other))}\n只加几道题：把新题单独存一张表。\n要另开一批：加 --out 新文件夹名。",
                                      f"This table was already run with the same platforms and samples. It finished on {_day(old['finished_at'])}: {other}\nIts questions, their order or the client names differ now, so this would be a new batch, paid in full. Nothing was submitted.\nSee those results or collect what failed: askcrawl batch {_quote(str(other))}\nAsk it all again: askcrawl again {_quote(str(other))}\nMore questions: put only the new ones in a new table.\nStart a new batch anyway: add --out NEW_FOLDER."))
            else:
                raise BatchError(_say(state, f"表格、平台或次数改过了，这会算新的一批，要重新收费。上一批还没跑完，在 {other}。\n接着跑上一批：askcrawl batch {_quote(str(other))} --max-spend {old['max_spend']}\n要另开一批：加 --out 新文件夹名。",
                                      f"The table, platforms or samples changed, so this would be a new batch, paid in full. The last one is not finished: {other}\nContinue it: askcrawl batch {_quote(str(other))} --max-spend {old['max_spend']}\nStart a new one anyway: add --out NEW_FOLDER."))
    return _Runner(client, folder, state, max_spend, on_progress).go()


def _batches() -> Iterable[Tuple[Path, State]]:
    """The batches in this folder, whatever their folders are called."""
    for each in sorted(Path(".").glob("*/batch.json")):
        try:
            state = _load(each.parent)
        except (ValueError, OSError):
            continue
        if isinstance(state, dict) and {"source", "run", "rows", "orders"} <= state.keys():  # Not a batch.json of some other program.
            yield each.parent, state


def _same_table(old: State, new: State) -> bool:
    """The same file, however its path was written. Questions given in code have no file: an unfinished batch of them counts, a finished one only with the same questions."""
    if old["source"] is None or new["source"] is None:
        same: Callable[[State], List[Any]] = lambda state: sorted([each["prompt"], each["times"]] for each in state["rows"])
        return bool(old["source"] == new["source"]) and (not all(each["done"] for each in old["orders"]) or same(old) == same(new))
    return Path(old["source"]).resolve() == Path(new["source"]).resolve()


def run_again(client: "AskCrawl", folder: Union[str, "os.PathLike[str]"], max_spend: Optional[Money], out: Union[str, "os.PathLike[str]", None], on_progress: Optional[Callable[[str], None]]) -> Batch:
    before = Path(folder)
    old = _load(before)
    if not old["orders"] or not all(each["done"] for each in old["orders"]):
        raise BatchError(_say(old, f"{before} 还没跑完，没有新提交。先接着跑：askcrawl batch {_quote(str(before))} --max-spend {old['max_spend']}",
                              f"{before} is not finished, so nothing new was submitted. Continue it first: askcrawl batch {_quote(str(before))} --max-spend {old['max_spend']}"))
    run = old["run"] + 1
    target = Path(out) if out is not None else before.with_name(re.sub(r"-run-\d+$", "", before.resolve().name if before.name in ("", ".", "..") else before.name) + f"-run-{run}")
    if (target / "batch.json").exists():
        state = _load(target)
        if (state["id"], state["run"]) != (old["id"], run):
            raise BatchError(_say(old, f"{target} 里是另一批，换一个 --out。", f"{target} holds a different batch. Pick another --out."))
    else:
        orders = [_order(old["id"], run, at, each["client"], each["prompts"], each["samples"], each["first"], old["engines"], old["options"]) for at, each in enumerate(old["orders"])]
        state = {**old, "run": run, "previous": str(before), "max_spend": None, "key_id": None, "started_at": None, "finished_at": None, "orders": orders}
    # The last limit was agreed for this very batch, so it still holds unless a new one is given.
    return _Runner(client, target, state, max_spend if max_spend is not None else state["max_spend"] or old["max_spend"], on_progress).go()


# ---- the table ------------------------------------------------------------------------------------------------


def read_questions(path: str) -> List[Tuple[str, str]]:
    """The (client, question) rows of a CSV file in UTF-8."""
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        raise BatchError(f"找不到 {path} / No such file: {path}") from None
    except UnicodeDecodeError:
        raise BatchError(f"{path} 不是 UTF-8。在 Excel 里另存为“CSV UTF-8（逗号分隔）”再试。/ {path} is not UTF-8. In Excel, save it as “CSV UTF-8 (Comma delimited)”.") from None
    table = [row for row in csv.reader(io.StringIO(text, newline="")) if any(cell.strip(SPACE) for cell in row)]
    heads = [cell.strip(SPACE).lower() for cell in table[0]] if table else []
    asked = next((at for at, head in enumerate(heads) if head in PROMPT_HEADS), None)
    if asked is None:
        raise BatchError(f"{path} 第一行要有一列叫 prompt（也认“题”“问题”），可以再有一列 client（也认“客户”）。/ The first line of {path} needs a column called prompt, and can have one called client.")
    owner = next((at for at, head in enumerate(heads) if head in CLIENT_HEADS), None)
    return _rows({"prompt": row[asked] if asked < len(row) else "", "client": row[owner] if owner is not None and owner < len(row) else ""} for row in table[1:])


def _rows(questions: Iterable[Union[str, Mapping[str, Any]]]) -> List[Tuple[str, str]]:
    rows = [("", each) if isinstance(each, str) else (str(each.get("client") or ""), str(each.get("prompt") or "")) for each in questions]
    rows = [(client.strip(SPACE), prompt.strip(SPACE)) for client, prompt in rows if prompt.strip(SPACE)]
    if not rows:
        raise BatchError("没有题目。/ There are no questions.")
    return rows


def _merge(rows: List[Tuple[str, str]], samples: int) -> List[Dict[str, Any]]:
    return [{"client": client, "prompt": prompt, "times": count * samples} for (client, prompt), count in Counter(rows).items()]


def _split(state: State, limit: int) -> List[Order]:
    """Jobs within the limits, one client each, so that every charge belongs to one client."""
    engines, orders = len(state["engines"]), []  # type: ignore[var-annotated]
    if sum(each["times"] for each in state["rows"]) * engines <= SMALL:
        limit = min(limit, SMALL_JOB)
    groups: Dict[Tuple[str, int], List[str]] = {}
    for each in state["rows"]:
        groups.setdefault((each["client"], each["times"]), []).append(each["prompt"])
    for (client, times), prompts in groups.items():
        first = 1
        while first <= times:
            samples = min(times - first + 1, MAX_SAMPLES, limit // engines)
            size = min(MAX_PROMPTS, limit // (engines * samples))
            for at in range(0, len(prompts), size):
                orders.append(_order(state["id"], state["run"], len(orders), client, prompts[at:at + size], samples, first, state["engines"], state["options"]))
            first += samples
    return orders


def _order(batch_id: str, run: int, at: int, client: str, prompts: List[str], samples: int, first: int, engines: List[str], options: Dict[str, Any]) -> Order:
    return {"client": client, "prompts": prompts, "samples": samples, "first": first, "key": "batch-" + _digest([batch_id, run, at, prompts, samples, engines, options])[:40],
            "max_charge": None, "sent_at": None, "jobs": [], "failed": 0, "done": False}


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ---- running it -----------------------------------------------------------------------------------------------


class _Runner:
    def __init__(self, client: "AskCrawl", folder: Path, state: State, max_spend: Optional[Money], on_progress: Optional[Callable[[str], None]]):
        from .client import DEMO_KEY, AskCrawlError
        self.client, self.folder, self.state, self.note = copy.copy(client), folder, state, on_progress or (lambda text: None)
        self.client._on_wait = self.waiting
        self.refusal, self.demo = AskCrawlError, client.api_key == DEMO_KEY
        self.limit = None if max_spend is None or self.demo else _limit(max_spend)
        self.retried: Set[str] = set()
        self.reused = 0
        self.short, self.skipped = 0, 0  # What the limit left out: its cost and its number of answers.
        self.locked = False

    def say(self, zh: str, en: str) -> str:
        return _say(self.state, zh, en)

    def waiting(self, seconds: float, error: "AskCrawlError") -> None:
        if seconds >= LONG_WAIT:
            until = datetime.now() + timedelta(seconds=seconds)
            self.note(self.say(f"{error.payload.get('message_zh') or error.message}。要等到 {until:%m-%d %H:%M} 才能接着提交，这边会一直等。可以先停下（Ctrl+C），到点再运行同一条命令，会接着跑，不会重复收费。",
                               f"{error.message}. The next request has to wait until {until:%m-%d %H:%M}, and this keeps waiting. You can stop it (Ctrl+C) and run the same command then: it continues, and nothing is charged twice."))

    def go(self) -> Batch:
        if (self.folder / "batch.json").exists():
            self.lock()
            self.state = _load(self.folder)  # Another run may have moved on since it was read.
        try:
            return self.work()
        except Exception:
            # Hand over what has been collected and paid for so far.
            answers = _answers(self.folder, self.state) if self.locked else []
            if answers:
                self.tables(answers)
                self.note(self.say(f"已经取回的 {len(answers):,} 条先写进了 {self.folder}", f"The {len(answers):,} answers collected so far are in {self.folder}"))
            raise
        finally:
            if self.locked:
                (self.folder / "lock").unlink()

    def lock(self) -> None:
        """One run per folder at a time: two would each count only their own spending against the limit."""
        path = self.folder / "lock"
        self.folder.mkdir(parents=True, exist_ok=True)
        try:
            with open(path, "x") as file:
                file.write(str(os.getpid()))
        except FileExistsError:
            pid = path.read_text().strip()
            if pid.isdigit() and int(pid) != os.getpid() and _alive(int(pid)):
                raise BatchError(self.say(f"另一个进程（{pid}）正在跑 {self.folder}，等它跑完。要是确定没有，删掉 {path} 再试。", f"Another process ({pid}) is running {self.folder}. Wait for it, or delete {path} if you are sure it is not.")) from None
            path.write_text(str(os.getpid()))  # Left by a run that was killed.
        self.locked = True

    def work(self) -> Batch:
        state = self.state
        account: Dict[str, Any] = {} if self.demo else self.client.account()
        internal = "internal_budget" in (account.get("key") or {})
        have = 0 if self.demo else _spendable(account)
        self.retry_budget = (have or 0) if internal else None
        jobs = account.get("jobs") or {}
        if not state["orders"]:
            state["orders"] = _split(state, min(MAX_ANSWERS, jobs.get("max_open_answers") or MAX_ANSWERS))
        orders: List[Order] = state["orders"]
        key_id = (account.get("key") or {}).get("id")
        if state["key_id"] not in (None, key_id) and any(each["sent_at"] and not each["jobs"] for each in orders) and not self.same_account():
            raise BatchError(self.say("有一单发出去了还没收到回执，要用当时那把 Key 接着跑，换到别的账户会重复收费。没有提交新的。\n那把 Key 不能用了、新 Key 又确定是同一个账户的，加 --out 新文件夹名再跑原来的命令：同一个账户里，同样的单不会收两次钱。",
                                      "One job was sent and its receipt never arrived. Continue with the API key you used then: another account would pay for it twice. Nothing new was submitted.\nIf that key is gone and the new one belongs to the same account, run the original command with --out NEW_FOLDER: within one account the same job is never charged twice."))
        already = all(each["done"] for each in orders)
        for each in orders:
            if each["jobs"] and not each["done"]:
                self.refresh(each)
            elif each["failed"] and self.limit is not None:
                try:
                    self.refresh(each)
                except self.refusal:  # Too old to collect again. The saved answers are still here.
                    self.retried.add(each["key"])

        planned, unsent = sum(map(self.size, orders)), [each for each in orders if not each["jobs"]]
        blocked: Optional[Exception] = None
        try:
            # A job that was sent keeps its price: it may already exist, and its platform may be down by now.
            self.quote([each for each in unsent if not each["sent_at"]])
        except self.refusal as error:
            if not any(each["jobs"] for each in orders):
                raise
            blocked = error
        total = 0 if blocked else self.committed()
        result = Batch(str(self.folder), False, planned, len(orders), _usd(total))
        if not blocked:
            self.announce(planned, total, already)
        if unsent and self.limit is None and not blocked and any(each["sent_at"] for each in orders):
            self.collect(0, [])  # Read what is already paid for, submit nothing.
            answers = _answers(self.folder, state)
            by_client, charged = self.tables(answers)
            sent, lost = sum(bool(each["sent_at"]) for each in orders), sum(bool(each["sent_at"]) and not each["jobs"] for each in orders)
            result.answers, result.charged, result.charged_by_client = answers, _usd(charged), {name: _usd(row["charged"]) for name, row in by_client.items()}
            result.missing = [each for each in answers if each["status"] != "answered"]
            result.summary = self.say(
                f"这次没有新提交。之前已提交 {sent} 单，已收 ${_usd(charged)}{f'；其中 {lost} 单没收到回执，收没收费要接着跑才知道' if lost else ''}。已经取回的 {len(answers):,} 条在 {self.folder}\n接着跑完就加上 --max-spend {_usd(total)}（整批的上限，已收的算在里面）",
                f"Nothing new was submitted this time. {sent} job(s) were submitted earlier and ${_usd(charged)} was charged{f'; {lost} of them never got a receipt, and only continuing shows whether they were charged' if lost else ''}. The {len(answers):,} answers collected so far are in {self.folder}\nTo finish the batch, add --max-spend {_usd(total)} (for the whole batch, including what was charged)")
            return result
        if unsent and self.limit is None and not blocked:
            result.summary = self.say(
                f"只报价，没有提交，没有收费。{'要自己的 Key 才能跑：https://www.askcrawl.com/console/keys/' if self.demo else f'要跑就加上 --max-spend {_usd(total)}'}",
                f"Quote only. Nothing was submitted or charged. {'Running it needs your own key: https://www.askcrawl.com/console/keys/' if self.demo else f'To run it, add --max-spend {_usd(total)}'}")
            return result
        if unsent and self.limit is not None and not blocked:
            sent = sum(bool(each["sent_at"]) for each in orders)
            before = self.say(f"之前提交的 {sent} 单不受影响，这次没有提交新的。", f"The {sent} job(s) submitted earlier are not affected. Nothing new was submitted.") if sent else self.say("一单都没有提交。", "Nothing was submitted.")
            # A job sent without a receipt may already be held. Do not count it twice.
            need = sum(_micros(each["max_charge"]) for each in unsent if not each["sent_at"])
            if total > self.limit:
                blocked = BatchError(self.say(f"最多要 ${_usd(total)}，超过上限 ${_usd(self.limit)}，差 ${_usd(total - self.limit)}。{before}", f"This could cost ${_usd(total)}, which is ${_usd(total - self.limit)} over your limit of ${_usd(self.limit)}. {before}"))
            elif have is None:
                blocked = BatchError(self.say(f"这把 Key 的预算暂不可用。{before}", f"This key's budget is unavailable. {before}"))
            elif internal and need > have:
                blocked = BatchError(self.say(f"最多要 ${_usd(need)}，这把 Key 剩余额度 ${_usd(have)}，差 ${_usd(need - have)}。{before}",
                                              f"This needs up to ${_usd(need)} and the remaining key allowance is ${_usd(have)}: ${_usd(need - have)} short. {before}"))
            elif need > have:
                blocked = BatchError(self.say(f"最多要 ${_usd(need)}，这把 Key 现在能用 ${_usd(have)}，差 ${_usd(need - have)}。{before}充值：https://www.askcrawl.com/zh/console/billing/",
                                              f"This needs up to ${_usd(need)} and this key can spend ${_usd(have)} now: ${_usd(need - have)} short. {before} Top up: https://www.askcrawl.com/console/billing/"))
        if blocked:
            if any(each["jobs"] for each in orders):
                self.limit = None  # Read what is already paid for, submit nothing.
                self.collect(0, [])
            raise blocked
        if self.limit is not None:
            state["max_spend"] = _usd(self.limit)
        state["key_id"], state["started_at"] = key_id, state["started_at"] or _now()
        if not self.locked:
            self.lock()
            if (self.folder / "batch.json").exists():
                raise BatchError(self.say(f"另一个进程刚在 {self.folder} 开始跑这一批，这次没有提交。", f"Another process has just started this batch in {self.folder}. Nothing was submitted here."))
        self.save()
        ours = sum(each["jobs"][-1]["pending"] for each in orders if each["jobs"])
        self.collect(max(1, (jobs.get("max_open_answers") or MAX_ANSWERS) - max(0, (jobs.get("open_answers") or 0) - ours)), unsent)
        state["finished_at"] = state["finished_at"] or _now()
        self.save()
        return self.finish(result)

    def same_account(self) -> bool:
        """Whether this key can read a job of the batch."""
        known = [job["id"] for each in self.state["orders"] for job in each["jobs"]]
        try:
            return bool(known) and bool(self.client.job(known[0]))
        except self.refusal:
            return False

    def announce(self, planned: int, total: int, already: bool) -> None:
        state, orders = self.state, self.state["orders"]
        rows, clients = state["rows"], len({each["client"] for each in state["rows"]})
        merged = state["lines"] - len(rows)
        if merged:
            self.note(self.say(f"有 {merged} 行和前面的题一样，合并成了重复次数：{state['lines']} 行 → {len(rows)} 道题。", f"{merged} line(s) repeat an earlier question and became extra runs of it: {state['lines']} lines → {len(rows)} questions."))
        owners = self.say(f"，{clients} 个客户", f", {clients} clients") if clients > 1 else ""
        self.note(self.say(f"一共 {planned:,} 条回答（{len(rows)} 道题 × {len(state['engines'])} 个平台{owners}），分 {len(orders)} 单，整批最多 ${_usd(total)}。",
                           f"{planned:,} answers ({len(rows)} questions × {len(state['engines'])} platform(s){owners}) in {len(orders)} job(s), at most ${_usd(total)} in all."))
        if self.client.source == "cli" and state["options"]:
            self.note(_option_summary(state["options"]))
        if self.screenshots is not None:
            self.note(self.say(f"其中截图最多 ${_usd(self.screenshots)}。", f"Of that, screenshots cost at most ${_usd(self.screenshots)}."))
        if already:
            failed = sum(each["failed"] for each in orders)
            self.note(self.say(f"这批 {_day(state['finished_at'])} 已经跑完了，直接用存好的结果，不会再收一次钱。", f"This batch finished on {_day(state['finished_at'])}. These are its saved results; it is not charged again.") if not failed or self.limit is None else
                      self.say(f"这批 {_day(state['finished_at'])} 已经跑完了，这次只补没采到的 {failed} 条，别的不再收钱。", f"This batch finished on {_day(state['finished_at'])}. Only the {failed} answer(s) that failed are collected now; the rest is not charged again."))
        elif any(each["sent_at"] for each in orders):
            self.note(self.say(f"接着上次跑：{sum(each['done'] for each in orders)} 单已经取完，{sum(bool(each['jobs']) and not each['done'] for each in orders)} 单在跑，{sum(not each['jobs'] for each in orders)} 单待提交。",
                               f"Continuing: {sum(each['done'] for each in orders)} job(s) finished, {sum(bool(each['jobs']) and not each['done'] for each in orders)} running, {sum(not each['jobs'] for each in orders)} to submit."))

    def body(self, order: Order) -> Dict[str, Any]:
        return {"prompts": order["prompts"], "engines": self.state["engines"], "samples": order["samples"], **self.state["options"]}

    def size(self, order: Order) -> int:
        return len(order["prompts"]) * len(self.state["engines"]) * int(order["samples"])

    def quote(self, orders: List[Order]) -> None:
        self.screenshots = 0 if self.client.source == "cli" and self.state["options"].get("screenshot") and not any(o["sent_at"] for o in self.state["orders"]) else None
        down: Set[str] = set()
        repeats: Dict[str, str] = {}
        for each in orders:
            quote: Any = self.client.quote(**self.body(each))
            each["max_charge"] = quote["max_charge"]
            if self.screenshots is not None:
                self.screenshots += _screenshot_cost(self.client, self.body(each), quote)
            down.update(quote.get("unavailable_engines") or [])
            for one in quote.get("repeat_notes") or []:
                repeats[one["engine"]] = self.say(one["message_zh"], one["message"])
        if down:
            self.note(self.say(f"{'、'.join(sorted(down))} 现在不能用，这部分会记成没采到，不收费；恢复后再运行同一条命令就能补。", f"{', '.join(sorted(down))}: not available now. Those answers are recorded as not collected and are free; run the same command later to fill them in."))
        for text in repeats.values():
            self.note(text)

    def committed(self) -> int:
        """The most this batch can still cost: settled jobs at their charge, everything else at its maximum."""
        return sum(sum(_micros(job["max_charge"] if job["pending"] else job["charged"]) for job in each["jobs"]) if each["jobs"] else _micros(each["max_charge"]) for each in self.state["orders"])

    def save(self) -> None:
        _write(self.folder / "batch.json", json.dumps(self.state, ensure_ascii=False, indent=1))

    def refresh(self, order: Order) -> None:
        """Read the jobs again, with any retry whose receipt was lost."""
        first = self.client.job(order["jobs"][0]["id"])
        ids = [first["id"], *(first.get("retry_job_ids") or [])]
        if ids != [each["id"] for each in order["jobs"]]:
            order["done"] = False
        order["jobs"] = [_seen(first), *(_seen(self.client.job(each)) for each in ids[1:])]

    def collect(self, room: int, queue: List[Order]) -> None:
        orders: List[Order] = self.state["orders"]
        for each in orders:
            if each["done"] and each["failed"]:
                self.retry(each)
        queue = list(queue)
        last = ""
        while True:
            active = [each for each in orders if each["jobs"] and not each["done"]]
            while queue and (not active or sum(each["jobs"][-1]["pending"] for each in active) + self.size(queue[0]) <= room):
                if not self.send(queue[0], bool(active)):
                    break
                active.append(queue.pop(0))
            if not active:
                return
            pause = min([self.check(each) for each in active])
            done = sum(self.size(each) for each in orders if each["done"]) + sum(self.size(each) - each["jobs"][-1]["pending"] for each in active if not each["done"])
            text = self.say(f"已提交 {sum(bool(each['jobs']) for each in orders)}/{len(orders)} 单，回来 {done:,}/{sum(map(self.size, orders)):,} 条", f"{sum(bool(each['jobs']) for each in orders)}/{len(orders)} job(s) submitted, {done:,}/{sum(map(self.size, orders)):,} answers back")
            if text != last:
                self.note(text)
                last = text
            time.sleep(pause)

    def send(self, order: Order, others: bool) -> bool:
        before = order["sent_at"]
        order["sent_at"] = before or _now()
        self.save()  # Written first: after a crash this job is known to have been sent.
        try:
            job = self.client.ask(**self.body(order), max_price=order["max_charge"], idempotency_key=order["key"])
        except self.refusal as error:
            # Too dear means no such job exists yet, so the next run may quote it afresh. The key stays the same either way.
            if error.charged is False and (before is None or error.code == "max_price_exceeded"):
                order["sent_at"] = None
                self.save()
            if error.code == "job_limit_exceeded" and others:
                return False  # Room comes back when an earlier job ends.
            raise
        order["jobs"] = [_seen(job)]
        self.save()
        if before is None and job["counts"]["pending"] == 0:
            self.reused += 1  # A new job has everything pending: this one ran before.
        return True

    def check(self, order: Order) -> float:
        """One look at a running job. Returns how long to wait before the next one."""
        job = self.client.job(order["jobs"][-1]["id"])
        order["jobs"][-1] = _seen(job)
        if job["counts"]["pending"]:
            return float(job.get("retry_after_seconds") or 15)
        if len(order["jobs"]) == 1 and job.get("retry_job_ids"):
            self.refresh(order)  # Collected again by an earlier run, whose receipt or folder was lost.
            return 0.0
        if job["counts"]["failed"] and self.retry(order):
            return 0.0
        answers = list(self.client.answers(order["jobs"][0]["id"], include_retries=len(order["jobs"]) > 1))
        if len(answers) != self.size(order) or any(each["status"] == "pending" for each in answers):
            raise BatchError(self.say(f"任务 {order['jobs'][0]['id']} 应该有 {self.size(order)} 条，取回来 {len(answers)} 条。没有新提交，稍后再运行同一条命令。", f"Job {order['jobs'][0]['id']} should have {self.size(order)} answers and {len(answers)} came back. Nothing new was submitted; run the same command again later."))
        order["failed"] = sum(each["status"] == "failed" for each in answers)
        _write(self.raw(order), json.dumps(answers, ensure_ascii=False))
        order["done"] = True
        self.save()
        return 0.0

    def retry(self, order: Order) -> bool:
        """Collect only what failed, once per run of the command and within the limit. A failed answer was not charged."""
        if self.limit is None or self.retry_budget == 0 or order["key"] in self.retried:
            return False
        self.retried.add(order["key"])
        try:
            quote = self.client.quote_retry(order["jobs"][0]["id"])
            if not quote["quote_id"]:
                return False
            if self.retry_budget is not None and _micros(quote["max_charge"]) > self.retry_budget:
                return False
            if self.committed() + _micros(quote["max_charge"]) > self.limit:
                self.short += _micros(quote["max_charge"])
                self.skipped += order["jobs"][-1]["failed"]
                return False
            order["done"] = False
            self.save()  # Written first, so that a crash right after sending is noticed.
            job = self.client.retry(order["jobs"][0]["id"], quote["quote_id"], max_price=quote["max_charge"])
        except self.refusal as error:
            if error.charged is not False:
                raise
            known = len(order["jobs"])
            self.refresh(order)  # A resend can be refused although the first one got through.
            if len(order["jobs"]) > known:
                self.save()
                return True
            self.note(self.say(f"没采到的这次补不了：{error.message}", f"What failed cannot be collected again now: {error.message}"))
            return False
        order["jobs"].append(_seen(job))
        self.save()
        return True

    def raw(self, order: Order) -> Path:
        return self.folder / "raw" / f"{self.state['orders'].index(order) + 1:03}.json"

    # ---- the folder -------------------------------------------------------------------------------------------

    def finish(self, result: Batch) -> Batch:
        state = self.state
        answers = _answers(self.folder, state)
        links = _screenshots(self.client, answers, self.note)
        by_client, charged = self.tables(answers, links)
        result.submitted, result.answers, result.charged = True, answers, _usd(charged)
        result.charged_by_client = {name: _usd(row["charged"]) for name, row in by_client.items()}
        result.missing = [each for each in answers if each["status"] != "answered"]
        counts = Counter(each["status"] for each in answers)
        lines = [self.say(f"跑完了：{len(answers):,} 条里 {counts['answered']:,} 条有回答，花了 ${_usd(charged)}。", f"Done: {counts['answered']:,} of {len(answers):,} answered, ${_usd(charged)} charged.")]
        if self.reused:
            lines.append(self.say(f"其中 {self.reused} 单以前就跑过，取回的是当时的回答，没有再收钱。要新的回答，{'用下面的 again' if state['previous'] else '加 --run ' + str(state['run'] + 1)}。", f"{self.reused} of the jobs had run before: these are the answers from then, not charged again. For new answers {'use the again command below' if state['previous'] else 'add --run ' + str(state['run'] + 1)}."))
        if len(by_client) > 1:
            lines += [f"  {name or self.say('（没写客户）', '(no client)')}  ${amount}" for name, amount in result.charged_by_client.items()]
        if self.skipped:
            result.needs_max_spend = _usd(self.committed() + self.short)
            lines.append(self.say(f"{counts['failed']} 条没采到，没收费，见 missing.csv。其中 {self.skipped} 条这次没去补：补上整批最多到 ${result.needs_max_spend}，超过上限 ${_usd(self.limit or 0)}。要补就运行同一条命令，改成 --max-spend {result.needs_max_spend}",
                                  f"{counts['failed']} could not be collected and were not charged: see missing.csv. {self.skipped} of them were not tried again: with them the batch could cost ${result.needs_max_spend}, over your limit of ${_usd(self.limit or 0)}. To collect them, run the same command with --max-spend {result.needs_max_spend}"))
        elif counts["failed"]:
            lines.append(self.say(f"{counts['failed']} 条没采到，没收费，见 missing.csv。再运行同一条命令，只补这几条。", f"{counts['failed']} could not be collected and were not charged: see missing.csv. Run the same command again to collect only those."))
        if counts["refused"] or counts["no_answer"]:
            lines.append(self.say(f"{counts['refused']} 条拒答、{counts['no_answer']} 条没出现 AI 回答，照常收费，不会自动补，也在 missing.csv。", f"{counts['refused']} refused and {counts['no_answer']} showed no AI answer. These are charged, are not asked again, and are in missing.csv too."))
        lines.append(self.say(f"结果在 {self.folder}", f"Results: {self.folder}"))
        if state["previous"]:
            lines += self.compare(result)
        lines += self.what_next(result)
        result.summary = "\n".join(lines)
        return result

    def tables(self, answers: List[Dict[str, Any]], links: Optional[Dict[str, str]] = None) -> Tuple[Dict[str, Dict[str, int]], int]:
        by_client: Dict[str, Dict[str, int]] = {}
        for order in self.state["orders"]:
            row = by_client.setdefault(order["client"], {"jobs": 0, "charged": 0})
            row["jobs"] += len(order["jobs"])
            row["charged"] += sum(_micros(job["charged"]) for job in order["jobs"])
        charged = sum(each["charged"] for each in by_client.values())

        def key(each: Dict[str, Any]) -> List[Any]:
            return [each["client"], each["prompt"], each["engine"], each["sample"]]
        urls: Callable[[Dict[str, Any], Any], str] = lambda each, cited: "\n".join(source["url"] for source in each.get("citations") or [] if source.get("cited") is cited)
        _table(self.folder / "answers.csv", ["client", "prompt", "engine", "sample", "status", "text", "sources_used", "sources_listed", "sources_unknown", "captured_at", "answer_id", "job_id", *_EXTRA_COLUMNS], [
            [*key(each), each["status"], each.get("text"), urls(each, True), urls(each, False), urls(each, None), (each.get("evidence") or {}).get("captured_at"), each["id"], each["job_id"], *_extra_values(each, links)] for each in answers])
        _table(self.folder / "sources.csv", ["client", "prompt", "engine", "sample", "use", "position", "title", "domain", "url", "answer_id"], [
            [*key(each), USE[source.get("cited")], source.get("position"), source.get("title"), source.get("domain"), source["url"], each["id"]] for each in answers for source in each.get("citations") or []])
        searches = [[*key(each), at, query, each["id"]] for each in answers for at, query in enumerate(each.get("search_queries") or [], 1)]
        if searches:
            _table(self.folder / "searches.csv", ["client", "prompt", "engine", "sample", "position", "search_query", "answer_id"], searches)
        _table(self.folder / "missing.csv", ["client", "prompt", "engine", "sample", "status", "charged", "failure_reason", "answer_id"], [
            [*key(each), each["status"], "no" if each["status"] == "failed" else "yes", each.get("failure_reason"), each["id"]] for each in answers if each["status"] != "answered"])
        rows = []
        for name, row in [*by_client.items(), (None, {"jobs": sum(each["jobs"] for each in by_client.values()), "charged": charged})]:
            counts = Counter(each["status"] for each in answers if name is None or each["client"] == name)
            rows.append([self.say("合计", "TOTAL") if name is None else name, sum(counts.values()), *(counts[status] for status in ("answered", "no_answer", "refused", "failed")), row["jobs"], _usd(row["charged"])])
        _table(self.folder / "costs.csv", ["client", "answers", "answered", "no_answer", "refused", "failed", "jobs", "charged_usd"], rows)
        return by_client, charged

    def what_next(self, result: Batch) -> List[str]:
        state = self.state
        sources = f"askcrawl sources {_quote(str(self.folder))}"
        result.next["sources"] = {"command": sources}
        lines = ["", self.say("还原这批来源要多少钱？免费报价：", "What would it cost to look up the original posts? Free quote:"), f"  {sources}"]
        try:
            again = sum(_micros(self.client.quote(**self.body(each))["max_charge"]) for each in state["orders"])
            command = f"askcrawl again {_quote(str(self.folder))} --max-spend {_usd(again)}"
            result.next["again"] = {"command": command, "max_charge": _usd(again)}
            lines += ["", self.say(f"原样再跑一次，看有什么变化（最多 ${_usd(again)}）：", f"Ask it all again and see what changed (at most ${_usd(again)}):"), f"  {command}"]
            added = None if state["options"] or not state["source"] or not os.path.exists(state["source"]) else self.another()
            if added and state["source"]:
                engine, cost = added
                command = f"askcrawl batch {_quote(state['source'])} --engines {engine} --samples {state['samples']} --max-spend {_usd(cost)}"
                result.next["add"] = {"command": command, "max_charge": _usd(cost), "engine": engine}
                lines += [self.say(f"同一批题再加一个平台 {engine}（最多 ${_usd(cost)}）：", f"The same questions on one more platform, {engine} (at most ${_usd(cost)}):"), f"  {command}",
                          self.say("  加题：把新题单独存一张表再跑，只付新题的钱。", "  More questions: put only the new ones in a new table, and pay only for those.")]
            have = _spendable(self.client.account())
            if again and have is not None:
                result.runs_left = have // again
                lines.append(self.say(f"这把 Key 剩余额度 ${_usd(have)}，够原样再跑 {result.runs_left} 次。", f"This key has ${_usd(have)} available, enough for {result.runs_left} more run(s).") if result.runs_left else
                             self.say(f"这把 Key 剩余额度 ${_usd(have)}，再跑一次还差 ${_usd(again - have)}。", f"This key has ${_usd(have)} available, ${_usd(again - have)} short of another run."))
        except (self.refusal, *OFFLINE):
            lines.append(self.say("下一批的报价这次没拿到，结果不受影响。", "The quote for the next batch could not be fetched. The results are not affected."))
        return lines

    def another(self) -> Optional[Tuple[str, int]]:
        state = self.state
        for engine in NEXT_ZH if state["lang"] == "zh" else NEXT_EN:
            if engine in state["engines"]:
                continue
            plan = {**state, "engines": [engine]}
            try:
                quotes = [self.client.quote(each["prompts"], [engine], each["samples"]) for each in _split(plan, MAX_ANSWERS)]
            except self.refusal:
                continue  # Not available, or not on trial credit.
            return engine, sum(_micros(each["max_charge"]) for each in quotes)
        return None

    # ---- two runs side by side --------------------------------------------------------------------------------

    def compare(self, result: Batch) -> List[str]:
        before_folder = Path(self.state["previous"])
        if not (before_folder / "batch.json").exists():
            return [self.say(f"上一期的文件夹 {before_folder} 不在了，这次没法对比。", f"The earlier folder {before_folder} is gone, so there is nothing to compare with.")]
        old = _load(before_folder)
        self.note(self.say("正在认每条回答推荐了谁（免费）……", "Reading who each answer recommends (free)…"))
        sides = [_answers(before_folder, old), result.answers]
        names = _Names(self.client, self.refusal, sides)
        cells: List[Dict[Cell, List[Dict[str, Any]]]] = []
        for side in sides:
            grouped: Dict[Cell, List[Dict[str, Any]]] = {}
            for each in side:
                grouped.setdefault((each["client"], each["prompt"], each["engine"]), []).append(each)
            cells.append(grouped)

        pages: List[List[Any]] = []
        for cell in cells[1]:
            good = [[each for each in side.get(cell, []) if each["status"] == "answered"] for side in cells]
            said = [names.count(side) for side in good]
            leaders = [{name for name, count in (each or {}).items() if count == max((each or {}).values())} for each in said]
            changed = "unknown" if not all(good) or None in said else "no" if leaders[0] & leaders[1] or leaders[0] == leaders[1] else "yes"
            different = min(len({" ".join((each.get("text") or "").split()) for each in side}) for side in good)
            # A side without answers has no pages to compare: that is not the same as pages that are gone.
            found = [_pages(side) if all(good) else {} for side in good]
            used = [{page for page, row in side.items() if row["used"]} for side in found]
            result.changes.append({
                "client": cell[0], "prompt": cell[1], "engine": cell[2], "changed": changed, "before": names.show(said[0], len(good[0])), "after": names.show(said[1], len(good[1])),
                "answers_before": len(good[0]), "answers_after": len(good[1]),
                # One question asked in two batches is never called a real change, however many samples: batches differ by themselves.
                "verdict": "not_enough" if different < JUDGEABLE else "single_prompt",
                "pages_used_before": len(used[0]) if all(good) else None, "pages_used_after": len(used[1]) if all(good) else None, "pages_used_both": len(used[0] & used[1]) if all(good) else None,
            })
            for page in [*found[0], *(each for each in found[1] if each not in found[0])]:
                rows = [side.get(page, {"title": None, "used": 0, "listed": 0, "unknown": 0}) for side in found]
                where = "both" if page in found[0] and page in found[1] else "gone" if page in found[0] else "new"
                pages.append([*cell, where, rows[1]["title"] or rows[0]["title"], page, *(row[use] for row in rows for use in ("used", "listed", "unknown"))])
        columns = ["client", "prompt", "engine", "changed", "before", "after", "answers_before", "answers_after", "verdict", "pages_used_before", "pages_used_after", "pages_used_both"]
        _table(self.folder / "compare-questions.csv", columns, [[each[name] for name in columns] for each in result.changes])
        _table(self.folder / "compare-pages.csv", ["client", "prompt", "engine", "change", "title", "url", "before_used", "before_listed", "before_unknown", "after_used", "after_listed", "after_unknown"], pages)
        overall, refusals = self.overall(old, sides, names)
        _table(self.folder / "compare-names.csv", ["client", "name", "engine", "before", "after", "answers_before", "answers_after", "verdict"], [list(each) for each in overall])

        moved = [each for each in result.changes if each["changed"] == "yes"]
        unknown = sum(each["changed"] == "unknown" for each in result.changes)
        lines = ["", self.say(f"和上次比（{_day(old['finished_at'])} → {_day(self.state['finished_at'])}）：{len(result.changes)} 组“题 × 平台”里，{len(moved)} 组换了推荐对象{f'，{unknown} 组缺回答或没认出来，比不了' if unknown else ''}。",
                              f"Compared with last time ({_day(old['finished_at'])} → {_day(self.state['finished_at'])}): {len(moved)} of {len(result.changes)} question and platform pairs changed who comes first{f'; {unknown} could not be compared' if unknown else ''}.")]
        nobody = self.say("没推荐谁", "nobody")
        lines += [f"  {each['prompt'][:40]} · {each['engine']}{f' · ' + each['client'] if each['client'] else ''}\n    {each['before'] or nobody} → {each['after'] or nobody}" for each in moved[:10]]
        if len(moved) > 10:
            lines.append(self.say(f"  还有 {len(moved) - 10} 组，见 compare-questions.csv", f"  {len(moved) - 10} more in compare-questions.csv"))
        if moved:
            lines.append(self.say("  单看一道题都说不准：同一道题再问一遍，答案本来就会变。能不能算真变化，看下面合起来的。", "  One question alone proves nothing: asked again, it can answer differently anyway. Look at the totals below."))
        sure = [each for each in overall if each[7] in ("up", "down")]
        for client, name, engine, was, now, _, _, verdict in sure:
            lines.append(self.say(f"  {'变多了' if verdict == 'up' else '变少了'}：{name} 在 {engine} 被提到 {was} → {now}{f'（{client}）' if client else ''}", f"  {'More' if verdict == 'up' else 'Less'}: {name} on {engine}, mentioned in {was} → {now}{f' ({client})' if client else ''}"))
        few = sum(each[7] in ("not_enough", "single_prompt") for each in overall)
        if few:
            lines.append(self.say(f"  {few} 项样本不够，说不准（每个平台至少要 10 道题、两期各 24 份不同的回答）。", f"  {few} total(s) have too few samples to tell (each platform needs at least 10 questions and 24 different answers in both runs)."))
        if len(overall) - few - len(sure):
            lines.append(self.say(f"  {len(overall) - few - len(sure)} 项样本够，但看不出差别。", f"  {len(overall) - few - len(sure)} total(s) have enough samples and show no clear difference."))
        lines += refusals
        kinds = Counter(each[3] for each in pages if each[6] or each[9])
        lines.append(self.say(f"  回答用上的网页：两期都有 {kinds['both']}，这次新出现 {kinds['new']}，这次没了 {kinds['gone']}（compare-pages.csv）。", f"  Pages the answers used: {kinds['both']} in both runs, {kinds['new']} new, {kinds['gone']} gone (compare-pages.csv)."))
        return lines

    def overall(self, old: State, sides: List[List[Dict[str, Any]]], names: "_Names") -> Tuple[List[Tuple[Any, ...]], List[str]]:
        """How often the five most recommended names are mentioned, per platform. The API decides what counts as a change."""
        rows: List[Tuple[Any, ...]] = []
        refusals: List[str] = []
        for client in dict.fromkeys(each["client"] for each in self.state["orders"]):
            jobs = [[job["id"] for order in state["orders"] if order["client"] == client for job in order["jobs"]] for state in (old, self.state)]
            total: Counter[str] = Counter()
            for side in sides:
                total.update(names.count([each for each in side if each["client"] == client and each["id"] in names.found]) or {})
            if not total:  # Say why there is no total instead of leaving it out.
                read = any(each["client"] == client and each["id"] in names.found for side in sides for each in side)
                refusals.append(self.say(f"  {client or '这批'}没有合起来的对比：{'两期的回答都没推荐谁' if read else '没认出回答推荐了谁，再运行同一条命令会重新认'}。",
                                         f"  There are no totals{f' for {client}' if client else ''}: {'no answer in either run recommends anyone' if read else 'who the answers recommend could not be read; run the same command to try again'}."))
            for name, _ in sorted(total.items(), key=lambda each: (-each[1], each[0]))[:5]:
                try:
                    report = self.client.compare(jobs[0], jobs[1], brand=name[:100], aliases=names.aliases(name))
                except self.refusal as error:
                    refusals.append(self.say(f"  {client or '这批'}合起来的对比没做成（一次最多比每期 20 单、两期共 5,000 条）：{error.message}", f"  The totals{f' for {client}' if client else ''} could not be compared (at most 20 jobs per run and 5,000 answers in all): {error.message}"))
                    break
                rows += [(client, name, row["engine"], _percent(row["a"]), _percent(row["b"]), row["a"]["sample_size"], row["b"]["sample_size"], row["verdict"]) for row in report["rows"] if row["metric"] == "mention_rate"]
        return rows, refusals


class _Names:
    """Who each answer recommends, read by the API's free recommendations report, with spellings of one name put together."""

    def __init__(self, client: "AskCrawl", refusal: Any, sides: List[List[Dict[str, Any]]]):
        jobs: Dict[str, List[str]] = {}
        for each in (each for side in sides for each in side if each["status"] == "answered"):
            jobs.setdefault(each["job_id"], []).append(each["id"])

        def read(job_id: str, ids: Optional[List[str]]) -> Dict[str, Any]:
            try:
                return client.recommendations(job_id, ids)
            except refusal:
                return {"answers": [], "summary": []}  # Those answers stay unknown.
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda each: read(*each), [(job, ids[at:at + 20]) for job, ids in jobs.items() for at in range(0, len(ids), 20)]))
        reports = [read(job, None) for job in jobs]
        self.spellings: Dict[str, str] = {}
        for item in (item for report in reports for item in report["summary"]):
            same = next((self.spellings[one.casefold()] for one in [item["name"], *item["variants"]] if one.casefold() in self.spellings), item["name"])
            for one in [item["name"], *item["variants"]]:
                self.spellings.setdefault(one.casefold(), same)
        self.found: Dict[str, Set[str]] = {
            answer["answer_id"]: {self.spellings.get(each["name"].casefold(), each["name"]) for each in answer["names"] if each["recommended"]}
            for report in reports for answer in report["answers"] if answer["names"] is not None}

    def count(self, answers: List[Dict[str, Any]]) -> Optional[Dict[str, int]]:
        """How many of the answers recommend each name. None when any of them could not be read."""
        if any(each["id"] not in self.found for each in answers):
            return None
        return dict(Counter(name for each in answers for name in self.found[each["id"]]))

    def show(self, counts: Optional[Dict[str, int]], of: int) -> str:
        return "?" if counts is None else ", ".join(f"{name} {count}/{of}" for name, count in sorted(counts.items(), key=lambda each: (-each[1], each[0])))

    def aliases(self, name: str) -> List[str]:
        return sorted(each for each, same in self.spellings.items() if same == name and each != name.casefold() and len(each) <= 100)[:20]


# ---- small things ---------------------------------------------------------------------------------------------

USE = {True: "used", False: "listed", None: "unknown"}


def _answers(folder: Path, state: State) -> List[Dict[str, Any]]:
    """Every answer in the order of the table, with its client and its number among all runs of the question."""
    place = {(each["client"], each["prompt"]): at for at, each in enumerate(state["rows"])}
    found: List[Dict[str, Any]] = []
    for at, order in enumerate(state["orders"], 1):
        if not order["done"]:
            continue
        for each in json.loads((folder / "raw" / f"{at:03}.json").read_text("utf-8")):
            found.append({**each, "client": order["client"], "prompt": order["prompts"][each["prompt_index"] - 1], "sample": each["sample"]["index"] + order["first"] - 1})
    return sorted(found, key=lambda each: (place[each["client"], each["prompt"]], each["engine"], each["sample"]))


def _pages(answers: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The pages behind some answers, and how many of them used each, only listed it, or do not say."""
    pages: Dict[str, Dict[str, Any]] = {}
    for each in answers:
        cards: Dict[str, List[Any]] = {}
        for source in each.get("citations") or []:
            page = _page(source["url"])
            pages.setdefault(page, {"title": None, "used": 0, "listed": 0, "unknown": 0})
            pages[page]["title"] = pages[page]["title"] or source.get("title")
            cards.setdefault(page, []).append(source.get("cited"))
        for page, cited in cards.items():
            pages[page]["used" if True in cited else "listed" if False in cited else "unknown"] += 1
    return pages


def _page(url: str) -> str:
    """One page, whatever tracking tags or position marks were on the link."""
    head, host, path, search, mark = re.match(r"([^:]*://)?([^/?#]*)([^?#]*)(?:\?([^#]*))?(?:#(.*))?", url, re.S).groups("")  # type: ignore[union-attr]
    query = "&".join(each for each in search.split("&") if not re.match(r"(utm_|fbclid|gclid|msclkid|srsltid|(ref|spm|from)(=|$))", each, re.I))
    return head + host.lower() + path.rstrip("/") + (f"?{query}" if query else "") + (f"#{mark}" if re.match(r"[!/]|.*=", mark, re.S) else "")


def _load(folder: Path) -> State:
    try:
        state: State = json.loads((folder / "batch.json").read_text("utf-8"))
    except FileNotFoundError:
        raise BatchError(f"{folder} 不是跑过的文件夹（里面没有 batch.json）。/ {folder} is not a batch folder: it has no batch.json.") from None
    return state


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(path.name + ".tmp")
    draft.write_bytes(text.encode("utf-8"))
    os.replace(draft, path)  # Whole or not at all.


def _table(path: Path, columns: List[str], rows: Iterable[Sequence[Any]]) -> None:
    # The BOM makes Excel read UTF-8.
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        table = csv.writer(file)
        table.writerow(columns)
        table.writerows([_cell(value) for value in row] for row in rows)


def _seen(job: Job) -> Dict[str, Any]:
    return {"id": job["id"], "created_at": job.get("created_at"), "max_charge": job["max_charge"], "charged": job["charged"], "pending": job["counts"]["pending"], "failed": job["counts"]["failed"]}


def _spendable(account: Dict[str, Any]) -> Optional[int]:
    """Only an absent allowance selects wallet funding. None means read existing jobs only."""
    key = account.get("key") or {}
    if "internal_budget" in key:
        budget = key["internal_budget"]
        if not isinstance(budget, dict) or budget.get("role") not in ("local", "commercial") or budget.get("status") != "active":
            return None
        remaining = budget.get("remaining")
        if not isinstance(remaining, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,6})?", remaining):
            return None
        return _micros(remaining)
    limits = (key.get("budget") or {}).values()
    return max(0, min([_micros(account["balance"]), *(_micros(each["remaining"]) for each in limits if each["remaining"] is not None)]))


def _limit(value: Money) -> int:
    try:
        amount = Decimal(str(value).strip().lstrip("$"))
        if amount.is_finite() and amount >= 0:
            return int(amount * 1_000_000)
    except InvalidOperation:
        pass
    raise BatchError(f"max-spend has to be an amount in US dollars, such as 20 or 0.5, not {value!r}.")


def _option_summary(opts: Mapping[str, Any]) -> str:
    # Do not log private webhook URLs, tags or brand names.
    fields = []
    for key in sorted(opts):
        value = opts[key]
        flag = ("--no-" if value is False else "--") + key.replace("_", "-")
        if key in ("tier", "country", "region", "wait"):
            flag += " " + shlex.quote(str(value))
        elif key in ("tags", "brands"):
            flag = f"{flag[:-1]} × {len(value)}"
        fields.append(flag)
    return "附加项 / Options: " + " ".join(fields)


def _screenshot_cost(client: "AskCrawl", body: Dict[str, Any], quote: Mapping[str, Any]) -> int:
    # Only the API knows the price. Compare the same job without either screenshot flag.
    plain = client.quote(**{k: v for k, v in body.items() if k not in ("screenshot", "screenshot_if_mentioned")})
    if sorted(plain.get("unavailable_engines", [])) != sorted(quote.get("unavailable_engines", [])):
        raise BatchError("报价时平台状态变了，请重新报价。/ Availability changed. Please quote again.")
    return _micros(quote["max_charge"]) - _micros(plain["max_charge"])


def _micros(amount: str) -> int:
    return int(Decimal(amount) * 1_000_000)


def _usd(micros: int) -> str:
    return _money(Decimal(micros) / 1_000_000)


def _percent(rate: Dict[str, Any]) -> str:
    return "" if rate["value"] is None else f"{int(rate['value'] * 100 + 0.5)}%"


def _alive(pid: int) -> bool:
    if os.name == "nt":
        return False  # Signal 0 is not a harmless question on Windows.
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _day(moment: Optional[str]) -> str:
    return (moment or _now())[:10]


def _quote(text: str) -> str:
    return shlex.quote(text)


def _say(state: State, zh: str, en: str) -> str:
    return zh if state["lang"] == "zh" else en
