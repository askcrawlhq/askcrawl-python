"""Python client for AskCrawl: real answers from AI platforms, with their sources, through a hosted API.

    from askcrawl import AskCrawl
    run = AskCrawl().ask_many(["best crm for small business"], ["chatgpt.web"], max_price="0.05", idempotency_key="crm-run-1")
    for answer in run:
        print(answer["engine"], answer["text"])

Docs: https://www.askcrawl.com/docs/
"""

from .batch import Batch, BatchError
from .client import DEMO_KEY, AskCrawl, AskCrawlError, WebhookError, __version__, verify_webhook
from .run import Run

__all__ = ["DEMO_KEY", "AskCrawl", "AskCrawlError", "Batch", "BatchError", "Run", "WebhookError", "verify_webhook"]
