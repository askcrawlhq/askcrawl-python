"""The AskCrawl client. Standard library only."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Union

DEFAULT_BASE_URL = "https://api.askcrawl.com"
Money = Union[str, int, float]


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


class AskCrawl:
    """A client for https://api.askcrawl.com.

    Only ``ask`` and data endpoint ``call`` s spend money. Both send a price ceiling and an idempotency key,
    so a retry never runs or charges twice.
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
        self.api_key = api_key or os.environ.get("ASKCRAWL_API_KEY")
        if not self.api_key:
            raise ValueError("Pass api_key or set ASKCRAWL_API_KEY. Create a key at https://www.askcrawl.com/console/keys/")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.source = source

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
    ) -> Dict[str, Any]:
        """Send one request and return the whole response (``code``, ``request_id``, ``data`` and ``page``).

        Follows the error's ``retry`` hint, but only for requests that are safe to repeat: a GET, a free request
        (``safe=True``), or one with an Idempotency-Key. ``same_key`` errors are retried only with an Idempotency-Key.
        """
        url = self.base_url + path
        if query:
            url += "?" + urllib.parse.urlencode({k: _text(v) for k, v in query.items() if v is not None})
        sent = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json", "User-Agent": "askcrawl-python/0.1.0"}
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
                with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=sent), timeout=self.timeout) as response:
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
                time.sleep(failure.retry_after_seconds or 2 ** attempt)
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if not repeatable or attempt > self.max_retries:
                    raise
                time.sleep(2 ** attempt)

    def _item(self, method: str, path: str, **kwargs: Any) -> Dict[str, Any]:
        return self.request(method, path, **kwargs)["data"]["item"]

    # ---- AI answers ------------------------------------------------------------------------------------------

    def quote(self, prompts: List[str], engines: List[str], samples: int = 1, **options: Any) -> Dict[str, Any]:
        """The maximum cost of a job. Free: creates nothing and holds nothing."""
        return self._item("POST", "/v1/answers/quote", body={"prompts": prompts, "engines": engines, "samples": samples, **options}, safe=True)

    def ask(
        self,
        prompts: List[str],
        engines: List[str],
        samples: int = 1,
        *,
        max_price: Money,
        idempotency_key: Optional[str] = None,
        **options: Any,
    ) -> Dict[str, Any]:
        """Submit a collection job (charged). Returns the job at once, before any answer is collected.

        ``max_price`` is required: if the job could cost more, nothing is submitted or charged.
        Pass your own ``idempotency_key`` to make retries across restarts safe. A submitted job cannot be cancelled.
        Other options (``country``, ``region``, ``tier``, ``prompt_set``, ``tags`` …) go straight into the request body.
        """
        headers = {"Idempotency-Key": idempotency_key or f"askcrawl-python-{uuid.uuid4()}", "X-Max-Price": _text(max_price)}
        return self._item("POST", "/v1/answers", body={"prompts": prompts, "engines": engines, "samples": samples, **options}, headers=headers)

    def job(self, job_id: str) -> Dict[str, Any]:
        """A job's status, counts, held and charged amounts."""
        return self._item("GET", f"/v1/jobs/{_seg(job_id)}")

    def wait(
        self,
        job_id: str,
        *,
        timeout: Optional[float] = None,
        on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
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

    def answers(self, job_id: str) -> Iterator[Dict[str, Any]]:
        """Every answer of a job, following the pages. Finished answers can be read while the job is running."""
        return self._pages("/v1/answers", {"job_id": job_id})

    def answer(self, answer_id: str) -> Dict[str, Any]:
        """One full answer with its sources and capture conditions."""
        return self._item("GET", f"/v1/answers/{_seg(answer_id)}")

    def evidence(self, answer_id: str) -> Dict[str, Any]:
        """Download links for an answer's evidence. They expire after a short time; ask again for fresh ones."""
        return self._item("GET", f"/v1/answers/{_seg(answer_id)}/evidence")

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
        """Call one data endpoint, e.g. ``client.call("/v1/serp/google/search", {"query": "best crm"})``.

        Charged only when data is returned. Returns the whole response: ``data["item"]``, ``warnings`` and ``meta``
        (what was charged). The endpoints, their methods and prices are in ``catalog()``.
        """
        headers = {"Idempotency-Key": idempotency_key or f"askcrawl-python-{uuid.uuid4()}"}
        if max_price is not None:
            headers["X-Max-Price"] = _text(max_price)
        if method.upper() == "GET":
            return self.request("GET", path, query=params, headers=headers)
        return self.request(method.upper(), path, body=params or {}, headers=headers)

    # ---- account and catalog ---------------------------------------------------------------------------------

    def account(self) -> Dict[str, Any]:
        """Balance, amount on hold, the key's limits and running jobs."""
        return self.request("GET", "/v1/account")["data"]

    def catalog(self) -> Dict[str, Any]:
        """Every platform and data endpoint with its price, regions and limits."""
        return self.request("GET", "/v1/catalog")["data"]

    def _pages(self, path: str, query: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        cursor = None
        while True:
            page = self.request("GET", path, query={**query, "cursor": cursor})
            yield from page["data"]["items"]
            cursor = (page.get("page") or {}).get("next_cursor")
            if not cursor:
                return


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _seg(value: str) -> str:
    return urllib.parse.quote(str(value), safe="")
