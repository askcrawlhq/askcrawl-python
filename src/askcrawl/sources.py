"""Read batch citations or a URL column. Quote locally from the catalog; pay only with a cap."""

from __future__ import annotations

import csv
import json
import os
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlsplit

from .batch import BatchError, _alive, _micros, _quote, _table, _usd, _write
from .client import AskCrawl, AskCrawlError, DEMO_KEY

RULES = json.loads(Path(__file__).with_name("post-links.json").read_text("utf8"))
METRICS = ["likes", "comments", "favorites", "shares", "views"]
COLUMNS = ["url", "platform", "author", "title", "published_at", *METRICS, "ai_count", "answer_count",
           "used", "listed_only", "unknown", "engines", "prompts", "charged_usd", "reason"]
UNSUPPORTED = "请先展开短链接，或换成支持的原帖网址 / Expand short links or supply a supported post URL"
WAIT = "请用同一把 Key 重跑原命令 / Run the same command again with the same key"
Row = Dict[str, Any]


def post_ref(url: str) -> Optional[Tuple[str, str]]:
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        parsed.port  # Check the port too.
    except ValueError:
        return None
    if not url.startswith(("https://", "http://")) or len(url) > 2048 or parsed.username is not None:
        return None
    path = parsed.path
    params = parse_qs(parsed.query, keep_blank_values=True)
    for rule in RULES:
        if not re.search(rule["host"], host):
            continue
        site = rule["site"]
        if site == "youtube" and (host == "youtu.be" or path == "/watch"):
            value = path[1:12] if host == "youtu.be" else params.get("v", [""])[0]
            return (site, "video:" + value) if re.fullmatch(r"[\w-]{11}", value, re.ASCII) else None
        if host == "redd.it":
            return (site, "post:" + path.strip("/").lower()) if re.fullmatch("/[A-Za-z0-9]+/?", path) else None
        if site == "wechat" and path == "/s":
            parts = [params.get(k, [""])[0] for k in ("__biz", "mid", "idx", "sn")]
            return (site, "article:" + "_".join(parts[:3])) if all(parts) else None
        for pattern, kind, fold in rule["paths"]:
            match = re.match(pattern, path, re.ASCII | (re.I if fold else 0))
            if match:
                value = next(part for part in match.groups() if part)
                return site, kind + ":" + (value.lower() if fold else value)
    return None


def read_sources(path: Path) -> Dict[str, Row]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = (row for row in csv.reader(file) if any(v.strip() for v in row))
        heads = [v.strip().lower() for v in next(rows, [])]
        column = next((s for s in heads if s in ("url", "网址", "链接", "来源网址")), None)
        if not column:
            raise BatchError("CSV 第一行要有 url、网址或链接 / CSV needs a url column")
        posts: Dict[str, Row] = {}
        for cells in rows:
            row = dict(zip(heads, cells))
            url = row.get(column, "").strip()
            if not url:
                continue
            site, identity = post_ref(url) or ("", url)
            post = posts.setdefault(site + ":" + identity, dict(url=url, site=site, answers={}, engines={}, prompts={}))
            for field in ("engine", "prompt"):
                if row.get(field):
                    post[field + "s"][row[field]] = True
            if row.get("answer_id"):
                rank = {"used": 2, "listed": 1}.get(row.get("use", ""), 0)
                answers = post["answers"]
                answers[row["answer_id"]] = max(rank, answers.get(row["answer_id"], 0))
    return posts


def output(post: Row, saved: Row) -> List[Any]:
    engines, prompts, answers = post["engines"], post["prompts"], post["answers"]
    counts: List[Any] = [list(answers.values()).count(rank) for rank in (2, 1, 0)]
    if answers and counts[2] == len(answers):
        counts[:2] = ["", ""]
    item = saved.get("item") or {}
    reason = saved.get("reason", "" if item else WAIT if post["site"] else UNSUPPORTED)
    return [item.get("url") or post["url"], post["site"], item.get("author"), item.get("title"), item.get("published_at"),
            *(item.get(metric) for metric in METRICS), len({e.split(".")[0] for e in engines}) if engines else None,
            len(answers) or None, *(counts if answers else [None] * 3), "\n".join(engines), "\n".join(prompts),
            _usd(saved["cost"]) if "cost" in saved else None, reason]


def receipt(client: AskCrawl, key: str) -> Row:
    return client.request("GET", "/v1/calls", query={"idempotency_key": key}, safe=True)["data"]


def fetch_post(client: AskCrawl, job: Row, resume: bool) -> Row:
    # Once a paid result expires, using the old key would buy it again. Only read its receipt.
    prior = receipt(client, job["key"]) if resume else {"state": "free"}
    state, paid = prior["state"], prior.get("charged")
    if state in ("expired", "failed", "retry_refused"):
        reason = prior.get("error_code") or state
        return {"cost": _micros(paid or "0"), "reason": f"{reason} ({prior.get('request_id')})"}
    if state == "settled":
        response = client.request("GET", f"/v1/calls/{prior['request_id']}/result", safe=True)
    elif state in ("free", "retryable"):
        try:
            response = client.call("/v1/posts/details/get", {"url": job["url"]}, max_price=_usd(job["price"]), idempotency_key=job["key"])
        except AskCrawlError as error:
            if error.charged is not False or error.code not in ("not_found", "invalid_params", "parameter_not_supported", "upstream_failed", "upstream_busy", "timeout"):
                raise
            return {"cost": 0, "reason": f"{error.code}: {error.message}"}
    else:
        raise BatchError(WAIT)
    if response["meta"].get("replayed") and paid is None:
        paid = receipt(client, job["key"])["charged"]
    cost = _micros(paid if paid is not None else response["meta"]["billing"]["amount"])
    item = response["data"].get("item")
    if not item:
        return {"cost": cost, "reason": "未取到原帖 / No public post returned"}
    fields = {key: item.get(key) for key in ("url", "title", "published_at")}
    fields["author"] = (item.get("author") or {}).get("name")
    fields.update({metric: (item.get("metrics") or {}).get(metric) for metric in METRICS})
    return {"cost": cost, "item": fields}


def sources(client: AskCrawl, name: str, limit: Optional[str]) -> None:
    path = Path(name)
    if path.is_dir():
        path = path / "sources.csv"
    if not path.is_file():
        raise BatchError("找不到网址表或 sources.csv / URL file or sources.csv not found")
    posts = read_sources(path)
    out = path.with_name("posts.csv" if path.name == "sources.csv" else path.stem + ".posts.csv")
    state = out.with_suffix(".progress.json")
    lock = out.with_suffix(".lock")
    if limit is None:
        _run(client, name, posts, out, state, limit)
        return
    if os.name != "nt" and lock.exists():
        pid = lock.read_text().strip()
        if pid.isdigit() and not _alive(int(pid)):
            lock.unlink()
    try:
        # On Windows a temporary file is deleted on process exit, even after a crash.
        # Do not use os.kill(pid, 0) to inspect another process on that platform.
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_TEMPORARY", 0), 0o600)
    except FileExistsError:
        raise BatchError("这张表正在运行 / Already running") from None
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        _run(client, name, posts, out, state, limit)
    finally:
        os.close(fd)
        if os.name != "nt":
            lock.unlink()


def _run(client: AskCrawl, name: str, posts: Dict[str, Row], out: Path, state: Path, limit: Optional[str]) -> None:
    if limit is not None and not re.fullmatch(r"\d+(?:\.\d{1,6})?", limit, re.ASCII):
        raise BatchError("--max-spend 请填美元金额 / Enter a USD amount, e.g. 0.50")
    if out.exists() and not state.exists():
        raise BatchError(f"缺少进度文件 / Missing progress file: {state}")
    saved: Dict[str, Row] = json.loads(state.read_text("utf8")) if state.exists() else {}
    waiting = {key: p for key, p in posts.items() if p["site"] and "cost" not in saved.get(key, {})}
    if any("cost" not in v and key not in posts for key, v in saved.items()):
        raise BatchError("还有一条请求待核对，请恢复原网址表 / Restore the original file to check a pending call")
    prices: Dict[str, str] = {}
    if waiting:
        spec = next(c for c in client.catalog()["capabilities"] if c["id"] == "posts.details.get")
        prices = spec["price"]["sites"]
    costs: Dict[str, List[int]] = {}
    for key, p in waiting.items():
        costs.setdefault(p["site"], []).append(saved[key]["price"] if key in saved else _micros(prices[p["site"]]))
    paid = sum(v.get("cost", 0) for v in saved.values())
    total = paid + sum(map(sum, costs.values()))
    skipped = sum(not p["site"] for p in posts.values())
    print(f"去重后 / Unique: {len(posts)} · 跳过 / Skipped: {skipped}")
    if skipped:
        print(UNSUPPORTED)
    for site, values in costs.items():
        print(f"{site} × {len(values)}  ${_usd(sum(values))}")
    print(f"已记账 / Recorded: ${_usd(paid)} · 整批最多 / Batch cap: ${_usd(total)}", flush=True)
    if limit is None:
        print(f"仅报价，确认后运行 / Quote only. To run:\n  askcrawl sources {_quote(name)} --max-spend {_usd(total)}")
        return
    if _micros(limit) < total:
        raise BatchError("超过预算，未提交 / Above --max-spend. Nothing submitted.")
    if waiting and client.api_key == DEMO_KEY:
        raise BatchError("请设置 ASKCRAWL_API_KEY / Set ASKCRAWL_API_KEY")
    key_id = client.account()["key"]["id"] if waiting else None

    def save() -> None:
        _write(state, json.dumps(saved, ensure_ascii=False))

    try:
        if not state.exists():
            save()
        for key, post in waiting.items():
            resume = key in saved
            if not resume:
                saved[key] = {"key": "sources-" + uuid.uuid4().hex, "url": post["url"], "price": _micros(prices[post["site"]]), "key_id": key_id}
                save()
            if saved[key]["key_id"] != key_id:
                raise BatchError(WAIT)
            saved[key] = fetch_post(client, saved[key], resume)
            save()
    finally:
        _table(out, COLUMNS, [output(p, saved.get(key, {})) for key, p in posts.items()])
    print(f"{out} · 已还原 / Retrieved: {sum('item' in saved.get(k, {}) for k in posts)} · 已记账 / Recorded: ${_usd(sum(v['cost'] for v in saved.values()))}")
