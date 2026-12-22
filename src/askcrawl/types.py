"""What the API returns, as types for editors and type checkers. At run time these are plain dicts."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict, Union

Money = Union[str, int, float]


class _PromptText(TypedDict):
    text: str


class Prompt(_PromptText, total=False):
    """A prompt with your own ID. ``id`` and ``meta`` come back with every answer as ``prompt_id`` and ``meta``."""

    id: str
    meta: Any


class _BrandName(TypedDict):
    brand: str


class Brand(_BrandName, total=False):
    aliases: List[str]
    exclude: List[str]
    domains: List[str]


class Counts(TypedDict):
    answered: int
    no_answer: int
    refused: int
    failed: int
    pending: int


class Quote(TypedDict, total=False):
    answers: int
    max_charge: str
    currency: str
    engines: List[Dict[str, Any]]
    unavailable_engines: List[str]


class RetryQuote(Quote, total=False):
    job_id: str
    quote_id: Optional[str]
    expires_at: Optional[str]
    rows: List[Dict[str, Any]]
    unavailable_rows: List[Dict[str, Any]]


class Job(TypedDict, total=False):
    id: str
    status: str
    total: int
    counts: Counts
    max_charge: str
    held: str
    charged: str
    engines: List[str]
    end_user: Optional[str]
    retry_of: str
    retry_job_ids: List[str]
    created_at: str
    completed_at: Optional[str]
    retry_after_seconds: Optional[int]


class Citation(TypedDict, total=False):
    position: int
    url: str
    domain: str
    title: Optional[str]
    snippet: Optional[str]
    cited: Optional[bool]
    """True: used in the answer. False: only found while searching. None: the platform does not say."""


class Product(TypedDict, total=False):
    position: int
    title: Optional[str]
    url: Optional[str]
    price: Optional[float]
    currency: Optional[str]
    price_text: Optional[str]
    seller: Optional[str]
    platform: Optional[str]


class BrandMention(TypedDict):
    brand: str
    key: str
    position: int
    cited: Optional[bool]


class Sample(TypedDict):
    index: int
    of: int


class Answer(TypedDict, total=False):
    id: str
    job_id: str
    engine: str
    prompt: str
    prompt_index: int
    prompt_id: Optional[str]
    meta: Any
    position: int
    sample: Sample
    status: str
    """answered, no_answer, refused, failed or pending. Only failed and pending are not charged."""
    failure_reason: Optional[str]
    text: Optional[str]
    markdown: Optional[str]
    citations: Optional[List[Citation]]
    search_queries: Optional[List[str]]
    products: Optional[List[Product]]
    brands: Optional[List[BrandMention]]
    conditions: Dict[str, Any]
    evidence: Dict[str, Any]


class AnswerRef(TypedDict):
    """Which answer a product or source came from."""

    answer_id: str
    engine: str
    prompt: str


class ProductRow(Product, AnswerRef, total=False):
    pass


class CitationRow(Citation, AnswerRef, total=False):
    pass


class Sentence(TypedDict):
    text: str
    start: int
    end: int


class Judgment(TypedDict):
    recommendation: str
    tone: str
    evidence: Optional[Sentence]
    limits: Optional[Sentence]


class JudgedBrand(TypedDict):
    brand: str
    mentioned: Optional[bool]
    position: Optional[int]
    cited: Optional[bool]
    sentence: Optional[Sentence]
    judgment: Optional[Judgment]


class JudgedAnswer(AnswerRef):
    brands: List[JudgedBrand]


class RecommendedName(TypedDict):
    name: str
    variants: List[str]
    count: int
    limited: int
    engines: List[str]
    prompts: List[str]
    answer_ids: List[str]
