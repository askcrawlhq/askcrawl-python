"""Python client for AskCrawl, the AI answer data API.

    from askcrawl import AskCrawl

    client = AskCrawl()  # reads ASKCRAWL_API_KEY
    quote = client.quote(["best crm for small business"], ["chatgpt.web", "perplexity.web"], samples=3)
    job = client.ask(["best crm for small business"], ["chatgpt.web", "perplexity.web"], samples=3,
                     max_price=quote["max_charge"])
    job = client.wait(job["id"])
    for answer in client.answers(job["id"]):
        print(answer["engine"], answer["status"], answer["text"])

Docs: https://www.askcrawl.com/docs/
"""

from .client import AskCrawl, AskCrawlError

__all__ = ["AskCrawl", "AskCrawlError"]
__version__ = "0.1.0"
