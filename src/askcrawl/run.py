"""The result of ``AskCrawl.ask_many``."""

from __future__ import annotations

import csv
import http.client
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterable, Iterator, Mapping, List, Optional, Sequence, Union

from .types import Answer, AnswerRef, Brand, CitationRow, JudgedAnswer, Job, ProductRow, RecommendedName

if TYPE_CHECKING:
    from .client import AskCrawl, AskCrawlError

CSV_COLUMNS = [
    "engine", "prompt", "prompt_id", "sample", "status", "failure_reason", "text", "sources_used", "sources_found",
    "search_queries", "captured_at", "answer_id", "job_id",
]


_EXTRA_COLUMNS = ["screenshot_url", "share_url", "actual_country", "actual_region"]


def _screenshots(client: "AskCrawl", answers: Iterable[Mapping[str, Any]], note: Callable[[str], None]) -> Dict[str, str]:
    from .client import AskCrawlError
    links = {}
    missed = 0
    for each in answers:
        if (each.get("evidence") or {}).get("screenshot"):
            try:
                url = client.evidence(each["id"]).get("screenshot_url")
            except (AskCrawlError, OSError, http.client.HTTPException):
                url = None
            if url:
                links[each["id"]] = url
            else:
                missed += 1
    if missed:
        note(f"{missed} 张截图没取到链接，可用回答编号再取。/ {missed} screenshot link(s) unavailable. Retry with the answer ID.")
    return links


def _extra_values(each: Mapping[str, Any], links: Optional[Dict[str, str]]) -> List[Any]:
    actual = (each.get("conditions") or {}).get("actual") or {}
    return [(links or {}).get(each["id"]), (each.get("evidence") or {}).get("share_url"), actual.get("country"), actual.get("region")]


class Run:
    """Every answer of one ``ask_many`` call: loop over it, or use ``answered`` and ``failed``.

    Nothing is dropped: an answer that could not be collected is in the loop too, with ``status`` ``"failed"`` and a
    ``failure_reason``. It was not charged.
    """

    def __init__(self, client: "AskCrawl", jobs: List[Job], answers: List[Answer], retry_error: Optional["AskCrawlError"], demo: bool):
        self._client = client
        self.jobs = jobs
        """The job you submitted, followed by one job per automatic retry."""
        self.answers = answers
        self.retry_error = retry_error
        """Why failed answers were not retried, if a retry was refused. They are still in ``failed``."""
        self.demo = demo
        """True when the public demo key was used: these are saved samples, not answers to your prompts."""

    @property
    def job_id(self) -> str:
        """The job ID. Reports and ``answers`` accept it."""
        return self.jobs[0]["id"]

    @property
    def answered(self) -> List[Answer]:
        """Answers with text."""
        return [each for each in self.answers if each["status"] == "answered"]

    @property
    def failed(self) -> List[Answer]:
        """Answers that could not be collected, each with a ``failure_reason``. Not charged."""
        return [each for each in self.answers if each["status"] == "failed"]

    @property
    def charged(self) -> str:
        """What the run cost in US dollars, retries included."""
        return _money(sum((Decimal(job["charged"]) for job in self.jobs), Decimal(0)))

    def __iter__(self) -> Iterator[Answer]:
        return iter(self.answers)

    def __len__(self) -> int:
        return len(self.answers)

    def __repr__(self) -> str:
        return f"<Run {self.job_id}: {len(self.answered)} answered, {len(self.failed)} failed, {len(self)} in all, ${self.charged}{' (demo samples)' if self.demo else ''}>"

    def citations(self) -> List[CitationRow]:
        """Every source of every answer, one row each. ``cited`` is True when the answer used it."""
        return [{**_ref(each), **source} for each in self.answers for source in each.get("citations") or []]

    def products(self) -> List[ProductRow]:
        """Every product card of every answer, one row each."""
        return [{**_ref(each), **card} for each in self.answers for card in each.get("products") or []]

    def judgments(self, brands: Sequence[Union[str, Brand]], *, judge: bool = True) -> List[JudgedAnswer]:
        """For each answer, whether it recommends, only mentions or advises against each brand, with the sentence. Free."""
        return [row for ids in self._batches() for row in self._client.judgments(ids[0], ids[1], brands, judge=judge)["answers"]]

    def recommendations(self) -> List[RecommendedName]:
        """The names the answers recommend, most recommended first. Free."""
        found: List[RecommendedName] = []
        jobs: List[str] = []
        for job_id, answer_ids in self._batches():
            self._client.recommendations(job_id, answer_ids)
            if job_id not in jobs:
                jobs.append(job_id)
        for job_id in jobs:
            found += self._client.recommendations(job_id)["summary"]
        if len(jobs) < 2:
            return found
        merged: Dict[str, RecommendedName] = {}
        for each in found:
            same = merged.setdefault(each["name"].casefold(), {"name": each["name"], "variants": [], "count": 0, "limited": 0, "engines": [], "prompts": [], "answer_ids": []})
            same["count"] += each["count"]
            same["limited"] += each.get("limited", 0)
            for field in ("variants", "engines", "prompts", "answer_ids"):
                same[field] += [value for value in each[field] if value not in same[field]]
        return sorted(merged.values(), key=lambda each: -each["count"])

    def to_csv(self, path: str) -> None:
        """Save one row per answer, failed ones included. Opens in Excel."""
        self._write_csv(path, None)

    def _write_csv(self, path: str, links: Optional[Dict[str, str]]) -> None:
        # The BOM makes Excel read UTF-8.
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            table = csv.writer(file)
            table.writerow(CSV_COLUMNS + (_EXTRA_COLUMNS if links is not None else []))
            for each in self.answers:
                sources = each.get("citations") or []
                table.writerow([_cell(value) for value in (
                    each["engine"], each["prompt"], each.get("prompt_id"), each["sample"]["index"], each["status"], each.get("failure_reason"), each.get("text"),
                    "\n".join(source["url"] for source in sources if source["cited"]), "\n".join(source["url"] for source in sources if not source["cited"]),
                    "\n".join(each.get("search_queries") or []), (each.get("evidence") or {}).get("captured_at"), each["id"], each["job_id"],
                    *(_extra_values(each, links) if links is not None else []),
                )])

    def _batches(self) -> Iterator[Any]:
        # Retried answers live in their own job, and a report call covers one job and at most 20 answers.
        by_job: Dict[str, List[str]] = {}
        for each in self.answered:
            by_job.setdefault(each["job_id"], []).append(each["id"])
        for job_id, ids in by_job.items():
            for at in range(0, len(ids), 20):
                yield job_id, ids[at:at + 20]


def _ref(answer: Answer) -> AnswerRef:
    return {"answer_id": answer["id"], "engine": answer["engine"], "prompt": answer["prompt"]}


def _money(value: Decimal) -> str:
    text = format(value, "f")
    return (text.rstrip("0").rstrip(".") or "0") if "." in text else text


def _cell(value: Any) -> Any:
    # Spreadsheets run text that starts like this as a formula.
    return f"'{value}" if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r") else value
