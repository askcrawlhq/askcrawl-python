"""The AskCrawl client. Standard library only."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from decimal import Decimal
from functools import wraps
from typing import Any, Callable, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, TypeVar, Union, cast

from .batch import Batch, run_again, run_batch
from .run import Run
from .types import Answer, Brand, Job, Money, Prompt, Quote, RetryQuote

__version__ = "0.5.0"
DEFAULT_BASE_URL = "https://api.askcrawl.com"
DEMO_KEY = "ac_DEMO-public-samples-no-charge"
"""The public demo key. It returns saved sample answers in the live format: nothing is collected or charged."""


class AskCrawlError(Exception):
    """An error returned by the API.

    ``charged`` is False for every error except ``settlement_unknown``, where billing is not known yet:
    send the same request again with the same idempotency key, never a new one.
    """

    def __init__(self, status: int, payload: Dict[str, Any]):
        self.status = status
        self.code: str = payload.get("code", "unknown")
        self.message: str = payload.get("message", "")
        self.charged = payload.get("charged")
        self.retry = payload.get("retry")
        self.retry_after_seconds = payload.get("retry_after_seconds")
        self.request_id = payload.get("request_id")
        self.docs_url = payload.get("docs_url")
        self.payload = payload
        super().__init__(f"{self.code}: {self.message}" + (f" ({self.docs_url})" if self.docs_url else ""))


_Method = TypeVar("_Method", bound=Callable[..., Any])


def _price_required(method: _Method) -> _Method:
    """Keep max_price required for type checkers and inspect.signature, but let the method explain omissions."""
    @wraps(method)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("max_price", None)
        return method(*args, **kwargs)

    return cast(_Method, wrapped)


def _missing_price(get_quote: Callable[[], Mapping[str, object]], method: str) -> TypeError:
    prefix = "max_price is required. Nothing was submitted or held."
    try:
        quote = get_quote()
        amount = quote.get("max_charge")
        if quote.get("currency") == "USD" and isinstance(amount, str) and re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", amount):
            return TypeError(f'{prefix} Free quote for this request: USD {amount} total. If you agree, add this argument.\nmax_price="{amount}"')
        reason = "The response had no valid USD total."
    except AskCrawlError as error:
        # Only local text: the API message and other fields can contain request data.
        if (error.status == 403 and error.code == "forbidden" and error.charged is False
                and error.payload.get("reason") == "demo_key"):
            reason = "The demo key does not support this quote. Use your own API key."
        elif error.code == "engine_unavailable":
            reason = "Choose an available engine."
        elif error.code == "trial_not_available":
            reason = "Choose an engine available on trial credit."
        elif error.status in (401, 403):
            reason = "Check your API key and permissions."
        elif error.status == 400:
            reason = "Check the request parameters and supported options."
        elif error.status == 429:
            reason = "Rate limit reached. Wait before trying again."
        else:
            reason = "The service could not provide a quote. Try again later."
    except Exception:
        reason = "Check your connection and request parameters."
    inputs = "queries and platforms" if method == "quote_sites" else "prompts, engines, samples and options"
    return TypeError(f"{prefix} Free quote failed. {reason} Call {method} with the original {inputs} before setting max_price.")


class AskCrawl:
    """A client for https://api.askcrawl.com.

    ``ask_many`` is the shortest way to a finished result. Methods that spend money (``ask``, ``ask_many``, ``retry``,
    ``search_sites``, ``call`` and ``run_monitor``) send an idempotency key, so a retry never runs or charges twice.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 60.0,
        max_retries: int = 3,
        source: Optional[str] = None,
    ):
        self.api_key = (api_key or os.environ.get("ASKCRAWL_API_KEY") or "").strip()  # A key read from a file often ends in a line break.
        if not self.api_key:
            raise ValueError("Pass api_key or set ASKCRAWL_API_KEY. Create a key at https://www.askcrawl.com/console/keys/?utm_source=askcrawl-python")
        # Checked here because the HTTP library would print the whole key in its own error.
        if not re.fullmatch(r"[\x21-\x7e]+", self.api_key):
            raise ValueError("The API key contains a space, a line break or another character that does not belong in it. Copy it again from https://www.askcrawl.com/console/keys/")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.source = source
        self._on_wait: Optional[Callable[[float, AskCrawlError], None]] = None  # Told before a wait the API asked for.

    # ---- low level -------------------------------------------------------------------------------------------

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Dict[str, Any]] = None,
        body: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        safe: bool = False,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Send one request and return the whole response (``code``, ``request_id``, ``data`` and ``page``).

        Follows the error's ``retry`` hint, but only for requests that are safe to repeat: a GET, a free request
        (``safe=True``), or one with an Idempotency-Key. ``same_key`` errors are retried only with an Idempotency-Key.
        """
        url = self.base_url + path
        if query:
            url += "?" + urllib.parse.urlencode({k: _text(v) for k, v in query.items() if v is not None})
        sent = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json", "User-Agent": f"askcrawl-python/{__version__}"}
        if self.source:
            sent["X-Source"] = self.source
        if body is not None:
            sent["Content-Type"] = "application/json"
        sent.update(headers or {})
        data = None if body is None else json.dumps(body).encode()
        keyed = "Idempotency-Key" in sent
        repeatable = method == "GET" or safe or keyed

        attempt = 0
        while True:
            attempt += 1
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=sent), timeout=timeout or self.timeout) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                try:
                    payload = json.load(error)
                except ValueError:
                    payload = {"code": "http_error", "message": f"HTTP {error.code}", "retry": "yes" if error.code >= 500 else "no"}
                finally:
                    error.close()
                failure = AskCrawlError(error.code, payload)
                can_retry = (failure.retry == "yes" and repeatable) or (failure.retry == "same_key" and keyed)
                if not can_retry or attempt > self.max_retries:
                    raise failure from None
                pause = failure.retry_after_seconds or 2 ** attempt
                if self._on_wait:
                    self._on_wait(pause, failure)
                time.sleep(pause)
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if not repeatable or attempt > self.max_retries:
                    raise
                time.sleep(2 ** attempt)

    def _item(self, method: str, path: str, **kwargs: Any) -> Any:
        return self.request(method, path, **kwargs)["data"]["item"]

    # ---- AI answers ------------------------------------------------------------------------------------------

    def quote(self, prompts: Sequence[Union[str, Prompt]], engines: Sequence[str], samples: int = 1, **options: Any) -> Quote:
        """The maximum cost of a job. Free: creates nothing and holds nothing."""
        return self._item("POST", "/v1/answers/quote", body={"prompts": _list(prompts), "engines": _list(engines), "samples": samples, **options}, safe=True)

    @_price_required
    def ask(
        self,
        prompts: Sequence[Union[str, Prompt]],
        engines: Sequence[str],
        samples: int = 1,
        *,
        max_price: Money,
        idempotency_key: Optional[str] = None,
        webhook_url: Optional[str] = None,
        wait: Optional[int] = None,
        **options: Any,
    ) -> Job:
        """Submit a collection job (charged). Returns the job at once, before any answer is collected.

        ``max_price`` is required: if the job could cost more, nothing is submitted or charged.
        Pass your own ``idempotency_key`` to make retries across restarts safe. Only queued answers with no send attempt can be cancelled. Cancellation releases the hold.
        ``webhook_url``: a public https URL that gets a signed ``job.completed`` event when the job ends (check it with
        ``verify_webhook``). ``wait``: up to 50 seconds to hold the reply until the job ends; if it ends in time the
        returned job is finished, otherwise check it later as usual.
        Other options (``country``, ``region``, ``tier``, ``prompt_set``, ``tags`` …) go straight into the request body.
        """
        if max_price is None:
            raise _missing_price(lambda: self.quote(prompts, engines, samples, **options), "quote")
        headers = {"Idempotency-Key": idempotency_key or f"askcrawl-python-{uuid.uuid4()}", "X-Max-Price": _text(max_price)}
        body: Dict[str, Any] = {"prompts": _list(prompts), "engines": _list(engines), "samples": samples, **options}
        if webhook_url is not None:
            body["webhook_url"] = webhook_url
        timeout = None
        if wait is not None:
            body["wait"] = wait
            timeout = max(self.timeout, wait + 15)
        return self._item("POST", "/v1/answers", body=body, headers=headers, timeout=timeout)

    @_price_required
    def ask_many(
        self,
        prompts: Sequence[Union[str, Prompt]],
        engines: Sequence[str],
        samples: int = 1,
        *,
        max_price: Money,
        idempotency_key: Optional[str] = None,
        retry_failed: int = 1,
        timeout: Optional[float] = None,
        on_progress: Optional[Callable[[Job], None]] = None,
        **options: Any,
    ) -> Run:
        """Ask every prompt on every engine, wait for the answers and return them all (charged per answer).

        Submits one job (up to 100 prompts and 500 answers), waits, and collects answers that failed again, at most
        ``retry_failed`` times. The whole run, retries included, never costs more than ``max_price``.

        Give your own ``idempotency_key``. If the script stops halfway, run it again with the same key: you get the same
        job back and pay nothing twice. For a fresh set of answers, change the key.

        ``timeout`` (seconds) raises ``TimeoutError``; the job keeps running and the same key picks it up later.
        ``on_progress`` is called with the job each time it is checked. Other options are those of ``ask``.
        """
        started = time.monotonic()

        def finish(job: Job) -> Job:
            if job["counts"]["pending"] == 0:
                return job
            left = None if timeout is None else max(0.0, timeout - (time.monotonic() - started))
            return self.wait(job["id"], timeout=left, on_progress=on_progress)

        # Holding the reply for up to 50 seconds saves a check when the engines are fast.
        first = self.ask(prompts, engines, samples, max_price=max_price, idempotency_key=idempotency_key, **{"wait": 50, **options})
        jobs = [finish(first)]
        demo = self.api_key == DEMO_KEY
        error: Optional[AskCrawlError] = None
        # A rerun finds the retries an earlier run already made, so it never starts more than retry_failed in all.
        for job_id in jobs[0].get("retry_job_ids") or []:
            jobs.append(finish(self.job(job_id)))
        while not demo and len(jobs) <= retry_failed and jobs[-1]["counts"]["failed"] > 0:
            try:
                quote = self.quote_retry(jobs[0]["id"])
                if not quote["quote_id"]:
                    break
                spent = sum((Decimal(job["charged"]) for job in jobs), Decimal(0))
                jobs.append(finish(self.retry(jobs[0]["id"], quote["quote_id"], max_price=str(Decimal(str(max_price)) - spent))))
            except AskCrawlError as refused:
                error = refused
                break
        found = list(self.answers(jobs[0]["id"], include_retries=len(jobs) > 1))
        if demo:
            # The demo job holds one sample per platform: keep the platforms that were asked for.
            wanted = _list(engines)
            found = [each for each in found if each["engine"] in wanted]
        return Run(self, jobs, found, error, demo)

    def batch(
        self,
        questions: Union[str, "os.PathLike[str]", Iterable[Union[str, Mapping[str, str]]]],
        engines: Union[str, Sequence[str], None] = None,
        samples: int = 1,
        *,
        max_spend: Optional[Money] = None,
        out: Union[str, "os.PathLike[str]", None] = None,
        run: int = 1,
        on_progress: Optional[Callable[[str], None]] = None,
        **options: Any,
    ) -> Batch:
        """Ask a whole table of questions, however many jobs it takes, and write the results to a folder (charged per answer).

        ``questions``: the path of a CSV file in UTF-8 with a ``prompt`` column and, if you like, a ``client`` column; or a
        list of questions or of ``{"prompt": …, "client": …}``; or the folder of an earlier batch, to continue it.
        Without ``max_spend`` it only quotes, for free. If the batch could cost more than ``max_spend``, nothing is submitted.
        Call it again with the same input after a break: it goes on where it stopped and pays for nothing twice. Answers
        that failed are collected once more; refusals and empty results are charged and are not.
        ``run``: use 2, 3, … to ask the same table afresh, or use ``again``. Other options are those of ``ask``.
        """
        return run_batch(self, questions, engines, samples, max_spend, out, run, on_progress, options)

    def again(
        self,
        folder: Union[str, "os.PathLike[str]"],
        *,
        max_spend: Optional[Money] = None,
        out: Union[str, "os.PathLike[str]", None] = None,
        on_progress: Optional[Callable[[str], None]] = None,
    ) -> Batch:
        """Ask a finished batch again, same questions, platforms and samples, and compare the two runs (charged per answer).

        Without ``max_spend`` the limit of the earlier run applies. ``changes`` has one row per question and platform.
        """
        return run_again(self, folder, max_spend, out, on_progress)

    def job(self, job_id: str) -> Job:
        """A job's status, counts, held and charged amounts."""
        return self._item("GET", f"/v1/jobs/{_seg(job_id)}")

    def wait(
        self,
        job_id: str,
        *,
        timeout: Optional[float] = None,
        on_progress: Optional[Callable[[Job], None]] = None,
    ) -> Job:
        """Check the job until no answer is pending, waiting ``retry_after_seconds`` between checks."""
        started = time.monotonic()
        while True:
            job = self.job(job_id)
            if on_progress:
                on_progress(job)
            if job["counts"]["pending"] == 0:
                return job
            pause = job.get("retry_after_seconds") or 15
            if timeout is not None and time.monotonic() - started + pause > timeout:
                raise TimeoutError(f"job {job_id} still has {job['counts']['pending']} pending answers")
            time.sleep(pause)

    def answers(self, job_id: str, *, include_retries: bool = False) -> Iterator[Answer]:
        """Every answer of a job, following the pages. Finished answers can be read while the job is running.

        ``include_retries``: put answers collected by ``retry`` in the places of the ones that failed.
        """
        return self._pages("/v1/answers", {"job_id": job_id, "limit": 100, **({"include_retries": True} if include_retries else {})})

    def answer(self, answer_id: str) -> Answer:
        """One full answer with its sources and capture conditions."""
        return self._item("GET", f"/v1/answers/{_seg(answer_id)}")

    def evidence(self, answer_id: str) -> Dict[str, Any]:
        """Download links for an answer's evidence. They expire after a short time; ask again for fresh ones."""
        return self._item("GET", f"/v1/answers/{_seg(answer_id)}/evidence")

    def jobs(self, **filters: Any) -> Iterator[Job]:
        """Your jobs, newest first. Filters: ``status``, ``from`` and ``to`` (ISO times), ``tag``, ``end_user``, ``keyword``.

        ``from`` is a Python keyword: pass it as ``jobs(**{"from": "2026-12-01T00:00:00Z"})``.
        """
        return self._pages("/v1/jobs", filters)

    def cancel(self, job_id: str) -> Dict[str, Any]:
        """Cancel answers that are still queued. Answers already sent finish and are charged. Safe to repeat."""
        return self._item("POST", f"/v1/jobs/{_seg(job_id)}/cancel", safe=True)

    def quote_retry(self, job_id: str) -> RetryQuote:
        """Which answers of a job failed and the most it would cost to collect only those. Free, valid for 15 minutes."""
        return self._item("POST", f"/v1/jobs/{_seg(job_id)}/retry/quote", safe=True)

    def retry(self, job_id: str, quote_id: str, *, max_price: Optional[Money] = None) -> Job:
        """Collect the failed answers in a retry quote (charged). A quote starts at most one job, however often you send it.

        Read the result with ``answers(job_id, include_retries=True)`` and the original job ID.
        """
        headers = {"Idempotency-Key": f"askcrawl-retry-{quote_id}"}
        if max_price is not None:
            headers["X-Max-Price"] = _text(max_price)
        return self._item("POST", f"/v1/jobs/{_seg(job_id)}/retry", body={"quote_id": quote_id}, headers=headers)

    # ---- reports (free) ------------------------------------------------------------------------------------

    def visibility(
        self,
        job_ids: Iterable[str],
        *,
        brand: Optional[str] = None,
        aliases: Optional[List[str]] = None,
        exclude: Optional[List[str]] = None,
        domains: Optional[List[str]] = None,
        **options: Any,
    ) -> Dict[str, Any]:
        """Brand mention and domain citation rates with 95% intervals, one row per platform and capture conditions."""
        body: Dict[str, Any] = {"job_ids": list(job_ids), **options}
        for name, value in (("brand", brand), ("aliases", aliases), ("exclude", exclude), ("domains", domains)):
            if value is not None:
                body[name] = value
        return self._item("POST", "/v1/reports/visibility", body=body, safe=True)

    def compare(self, a: Iterable[str], b: Iterable[str], **options: Any) -> Dict[str, Any]:
        """Compare an earlier batch of jobs (``a``) with a later one (``b``). Pass ``brand`` and/or ``domains``."""
        return self._item("POST", "/v1/reports/compare", body={"a": {"job_ids": list(a)}, "b": {"job_ids": list(b)}, **options}, safe=True)

    def judgments(self, job_id: str, answer_ids: Sequence[str], brands: Sequence[Union[str, Brand]], *, judge: bool = True) -> Dict[str, Any]:
        """Whether up to 20 answers mention, cite and recommend each brand, with the exact sentence.

        Recommendation and tone are judged by a model. ``judge=False`` uses fixed rules only and leaves them out.
        """
        body = {"job_id": job_id, "answer_ids": list(answer_ids), "brands": [{"brand": each} if isinstance(each, str) else each for each in _list(brands)], "judge": judge}
        return self._item("POST", "/v1/reports/judgments", body=body, safe=True)

    def recommendations(self, job_id: str, answer_ids: Optional[Sequence[str]] = None) -> Dict[str, Any]:
        """The names answers recommend. Pass up to 20 ``answer_ids`` to extract them; leave it out to read what was extracted."""
        return self._item("POST", "/v1/reports/recommendations", body={"job_id": job_id, **({} if answer_ids is None else {"answer_ids": list(answer_ids)})}, safe=True)

    def check_citations(self, job_ids: Sequence[str], urls: Sequence[Union[str, Dict[str, str]]]) -> Dict[str, Any]:
        """Whether collected answers used, only found, or never listed each of up to 200 articles. Every page is read for you.

        Each item is a URL, or a dict with ``url``, ``title`` or both. Give the title of WeChat articles: AI often cites
        them by temporary links that no URL can match. A match's ``matched_by`` says whether the URL or the title matched.
        """
        body: Dict[str, Any] = {"job_ids": _list(job_ids), "urls": _list(urls), "limit": 1000}
        report: Dict[str, Any] = {}
        while True:
            page = self.request("POST", "/v1/reports/citations", body=body, safe=True)
            item, cursor = page["data"]["item"], (page.get("page") or {}).get("next_cursor")
            known = {each["answer_id"] for each in report.get("answers", [])}
            report = {**item, "answers": report.get("answers", []) + [each for each in item["answers"] if each["answer_id"] not in known], "matches": report.get("matches", []) + item["matches"]}
            if not cursor:
                return report
            body["cursor"] = cursor

    def suggest_questions(self, brand: str, category: str, *, language: str = "en", competitors: Optional[Sequence[str]] = None) -> List[str]:
        """Ten questions buyers of a category would ask, without your brand or competitors in them. ``language``: ``en`` or ``zh``."""
        body = {"brand": brand, "category": category, "language": language, **({} if competitors is None else {"competitors": list(competitors)})}
        return self._item("POST", "/v1/questions/suggest", body=body, safe=True)["questions"]

    # ---- search several sites ---------------------------------------------------------------------------------

    def quote_sites(self, queries: Sequence[Union[str, Prompt]], platforms: Sequence[str]) -> Dict[str, Any]:
        """The most a multi-site search can cost, and whether each site is available. Free."""
        return self._item("POST", "/v1/sites/search/quote", body={"queries": _list(queries), "platforms": _list(platforms)}, safe=True)

    @_price_required
    def search_sites(self, queries: Sequence[Union[str, Prompt]], platforms: Sequence[str], *, max_price: Money, idempotency_key: Optional[str] = None) -> Dict[str, Any]:
        """Search several sites for several queries at once (charged per query and site). The results are posts, not AI answers.

        If ``status`` is ``pending``, read the rest later with ``site_search(batch_id)``: do not submit again.
        """
        if max_price is None:
            raise _missing_price(lambda: self.quote_sites(queries, platforms), "quote_sites")
        headers = {"Idempotency-Key": idempotency_key or f"askcrawl-python-{uuid.uuid4()}", "X-Max-Price": _text(max_price)}
        return self._item("POST", "/v1/sites/search", body={"queries": _list(queries), "platforms": _list(platforms)}, headers=headers, timeout=max(self.timeout, 65))

    def site_search(self, batch_id: str) -> Dict[str, Any]:
        """Read a multi-site search again, free, within 24 hours."""
        return self._item("GET", f"/v1/sites/search/{_seg(batch_id)}")

    # ---- data endpoints --------------------------------------------------------------------------------------

    def call(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        max_price: Optional[Money] = None,
        idempotency_key: Optional[str] = None,
        method: str = "GET",
    ) -> Dict[str, Any]:
        """Call one data endpoint. For retries across restarts, pass a saved ``idempotency_key``.

        Failed calls are free; some endpoints also charge when nothing is found, see their price in ``catalog()``.
        Returns the whole response: ``data["item"]``, ``warnings`` and ``meta`` (what was charged). The endpoints, their methods and prices are in ``catalog()``.
        """
        headers = {"Idempotency-Key": idempotency_key or f"askcrawl-python-{uuid.uuid4()}"}
        if max_price is not None:
            headers["X-Max-Price"] = _text(max_price)
        if method.upper() == "GET":
            return self.request("GET", path, query=params, headers=headers)
        return self.request(method.upper(), path, body=params or {}, headers=headers)

    # ---- monitors --------------------------------------------------------------------------------------------

    def create_monitor(self, monitor: Dict[str, Any]) -> Dict[str, Any]:
        """Create a monitor: the same request on a schedule (daily or weekly, at a UTC hour).

        IT SPENDS MONEY ON ITS OWN: each run is an ordinary charged job. Pass ``max_charge_per_run`` and/or
        ``max_charge_per_month`` (at least one); runs that would go over are skipped, and the monitor pauses itself
        when the balance is too low. Quote first.
        """
        return self._item("POST", "/v1/monitors", body=monitor, safe=True)

    def monitors(self, *, end_user: Optional[str] = None) -> Iterator[Dict[str, Any]]:
        """Every monitor in the account, newest first, following the pages. ``end_user`` keeps one customer's; ``""`` keeps those with none."""
        return self._pages("/v1/monitors", {} if end_user is None else {"end_user": end_user})

    def monitor(self, monitor_id: str) -> Dict[str, Any]:
        return self._item("GET", f"/v1/monitors/{_seg(monitor_id)}")

    def update_monitor(self, monitor_id: str, changes: Dict[str, Any]) -> Dict[str, Any]:
        """Change a monitor. ``{"state": "paused"}`` pauses it, ``{"state": "active"}`` resumes it."""
        return self._item("PATCH", f"/v1/monitors/{_seg(monitor_id)}", body=changes, safe=True)

    def delete_monitor(self, monitor_id: str) -> Dict[str, Any]:
        """Delete a monitor. It never runs again; its runs and jobs stay readable."""
        return self._item("DELETE", f"/v1/monitors/{_seg(monitor_id)}", safe=True)

    def monitor_runs(self, monitor_id: str) -> Iterator[Dict[str, Any]]:
        """A monitor's runs, newest first, each with its job, cost, summary and changes since the run before."""
        return self._pages(f"/v1/monitors/{_seg(monitor_id)}/runs", {})

    def run_monitor(self, monitor_id: str, *, idempotency_key: Optional[str] = None, revision: Optional[int] = None) -> Dict[str, Any]:
        """Run a monitor now (charged, within its limits). Pass your own ``idempotency_key`` to make retries
        safe, and the ``revision`` you read to run nothing if the monitor has changed since."""
        headers = {"Idempotency-Key": idempotency_key or f"askcrawl-python-{uuid.uuid4()}"}
        return self._item("POST", f"/v1/monitors/{_seg(monitor_id)}/run", body=None if revision is None else {"revision": revision}, headers=headers)

    # ---- account and catalog ---------------------------------------------------------------------------------

    def account(self) -> Dict[str, Any]:
        """Balance, amount on hold, the key's limits and running jobs."""
        return self.request("GET", "/v1/account")["data"]

    def catalog(self) -> Dict[str, Any]:
        """Every platform and data endpoint with its price, regions and limits."""
        return self.request("GET", "/v1/catalog")["data"]

    def _pages(self, path: str, query: Dict[str, Any]) -> Iterator[Any]:
        cursor = None
        while True:
            page = self.request("GET", path, query={**query, "cursor": cursor})
            yield from page["data"]["items"]
            cursor = (page.get("page") or {}).get("next_cursor")
            if not cursor:
                return


class WebhookError(Exception):
    """A webhook that could not be verified: refuse it (for example with HTTP 400)."""


def verify_webhook(
    secret: str,
    headers: Mapping[str, str],
    body: Union[bytes, str],
    tolerance: int = 300,
    *,
    now: Optional[float] = None,
) -> Dict[str, Any]:
    """Check a webhook's signature and return the event.

    ``secret`` is the ``whsec_…`` signing secret from the console, ``headers`` the request headers (any case)
    and ``body`` the raw request body exactly as received, before any JSON parsing. Raises ``WebhookError``
    when the signature does not match or the timestamp is more than ``tolerance`` seconds away, and ``ValueError``
    when ``secret`` is not a whole ``whsec_…`` secret (empty, cut short or missing the prefix).
    """
    key = _webhook_key(secret)
    lower = {k.lower(): v for k, v in headers.items()}
    msg_id, timestamp, signatures = lower.get("webhook-id"), lower.get("webhook-timestamp"), lower.get("webhook-signature")
    if not msg_id or not timestamp or not signatures:
        raise WebhookError("missing webhook-id, webhook-timestamp or webhook-signature")
    try:
        sent_at = int(timestamp)
    except ValueError:
        raise WebhookError("webhook-timestamp is not a number") from None
    if abs((time.time() if now is None else now) - sent_at) > tolerance:
        raise WebhookError("webhook-timestamp is too far from now")
    raw = body.encode() if isinstance(body, str) else body
    expected = base64.b64encode(hmac.new(key, f"{msg_id}.{timestamp}.".encode() + raw, hashlib.sha256).digest()).decode()
    if not any(hmac.compare_digest(each.encode(), f"v1,{expected}".encode()) for each in signatures.split()):
        raise WebhookError("no signature matches")
    return json.loads(raw)


_SECRET = re.compile(r"whsec_[A-Za-z0-9+/]{43}=")


def _webhook_key(secret: str) -> bytes:
    if not isinstance(secret, str) or not _SECRET.fullmatch(secret):
        raise ValueError("secret must be the whole whsec_… signing secret from the console")
    key = base64.b64decode(secret[len("whsec_"):], validate=True)
    if len(key) != 32:
        raise ValueError("secret must be the whole whsec_… signing secret from the console")
    return key


def _list(value: Any) -> List[Any]:
    # One prompt, engine or URL can be given on its own.
    return [value] if isinstance(value, (str, dict)) else list(value)


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _seg(value: str) -> str:
    return urllib.parse.quote(str(value), safe="")
