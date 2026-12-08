# askcrawl

**Get ChatGPT, Perplexity, Google AI Overview, Doubao (豆包) and DeepSeek answers with their sources and search queries as JSON.** `askcrawl` is the official Python client for the AskCrawl API, a hosted service: you send a prompt and a platform ID, and get back the answer text, the sources it cited or found, and the search queries the AI ran, in one JSON format for every platform.

**AskCrawl 官方 Python 客户端：调用远程 AskCrawl API，拿到 ChatGPT、Perplexity、Google AI 概览、豆包、DeepSeek 等 AI 平台的网页回答、引用来源和检索词（JSON）。** 你发问题和平台编号，拿回回答正文、引用来源和 AI 实际搜了什么，所有平台一个格式。

**This package does not scrape anything.** It is a small HTTPS client with no dependencies that calls `https://api.askcrawl.com`. It opens no browser, logs in to no AI account and never contacts the AI platforms from your machine; collection happens on the AskCrawl service (see [How the data is collected](#how-the-data-is-collected--数据怎么来的)).
**这个包本身不抓网页。** 它只是一个没有依赖的 HTTPS 客户端，请求 `https://api.askcrawl.com`：不在你的电脑上开浏览器、不登录任何 AI 账号，也不从你的机器去访问 AI 平台；采集在 AskCrawl 服务端完成（见[数据怎么来的](#how-the-data-is-collected--数据怎么来的)）。

Platforms include ChatGPT, Perplexity, Gemini, Google AI Overviews and AI Mode, Copilot, Claude, DeepSeek, Doubao (豆包), Tencent Yuanbao (元宝), Qwen (千问), ERNIE (文心), Baidu AI Search, Quark and Xiaohongshu Diandian. Use it for GEO (generative engine optimization) monitoring, AI brand monitoring and share of voice, LLM citation tracking, and for getting answers from AI websites and apps that have no official answer API.
适合：GEO 监测、AI 搜索里的品牌曝光和竞品份额、AI 引用来源追踪，以及在没有官方回答接口时拿到 ChatGPT 网页、豆包、DeepSeek App、元宝、千问等的回答（"豆包 API""DeepSeek 回答接口"）。

```bash
pip install askcrawl
```

Python 3.9+. Python 3.9+。

## Minimal example / 最小示例

`ac_DEMO-public-samples-no-charge` is a public demo key: no sign-up, no charge, nothing is collected. Whatever you submit, it returns the same finished demo job holding one real saved answer per open platform, in the live response format.
`ac_DEMO-public-samples-no-charge` 是公开演示 Key：不用注册、不收费、不采集。不管提交什么，都返回同一个已完成的演示任务，里面是每个开放平台一条真实采集的回答，格式和正式接口一样。

```python
import json
from askcrawl import AskCrawl

client = AskCrawl(api_key="ac_DEMO-public-samples-no-charge")
job = client.ask(["Which running shoes are best for flat feet?"], ["chatgpt.web"], max_price="0.05")

for answer in client.answers(job["id"]):
    if answer["engine"] != "chatgpt.web":
        continue  # the demo job holds one answer per platform
    print(json.dumps({
        "engine": answer["engine"],
        "prompt": answer["prompt"],
        "answer": answer["text"][:120] + "…",
        "sources": [{"url": c["url"], "title": c["title"], "cited": c["cited"]} for c in answer["citations"][:2]],
        "search_queries": answer["search_queries"],
        "captured_at": answer["evidence"]["captured_at"],
    }, indent=2, ensure_ascii=False))
```

Real output (run on 2026-12-09):
真实输出（2026-12-09 运行）：

```json
{
  "engine": "chatgpt.web",
  "prompt": "Which running shoes are best for flat feet?",
  "answer": "The best running shoes for flat feet are generally **stability running shoes with a wide, supportive base, comfortable c…",
  "sources": [
    {
      "url": "https://www.runnersworld.com/gear/a25750345/running-shoes-flat-feet/",
      "title": "The 9 Best Running Shoes for Flat Feet in 2026",
      "cited": true
    },
    {
      "url": "https://runrepeat.com/guides/best-flat-feet-running-shoes",
      "title": "7 Best Running Shoes For Flat Feet in 2026",
      "cited": true
    }
  ],
  "search_queries": [
    "best running shoes for flat feet stability shoes guide 2026"
  ],
  "captured_at": "2026-11-29T08:11:11Z"
}
```

Change both `"chatgpt.web"` to `"doubao.web"` and the same code prints the Doubao web answer; its search queries were:
把两处 `"chatgpt.web"` 换成 `"doubao.web"`，同一段代码打印豆包网页的回答，其中的检索词是：

```json
"search_queries": ["中小企业CRM软件推荐 2026", "中小企业CRM对比 便宜好用", "中小企业CRM软件怎么选", "国内主流CRM软件测评"]
```

In the API, the answer text is `text` (also `markdown`), the sources are `citations` and the searches are `search_queries`. `cited: true` means the source was used in the answer; `false` means it was only found while searching; `null` means the platform does not tell them apart. A field the platform does not provide is `null`, never guessed.
接口里回答正文是 `text`（还有 `markdown`），来源是 `citations`，检索词是 `search_queries`。`cited: true` 表示回答里用了这个来源，`false` 表示只在搜索时找到，`null` 表示平台分不出来。平台没给的字段是 `null`，不猜。

## How the data is collected / 数据怎么来的

- AskCrawl asks your prompt on the surface you choose: the AI platform's website, its mobile app, or its official API (for example `deepseek.api`, `perplexity.api`, `claude.api`). It does this on its own service, together with its data collection partners, and records the answer as that surface returned it. Each surface has its own platform ID and is never merged with another.
- You never hand over your own AI accounts, passwords or cookies. AskCrawl does not sell or rent accounts; your key only works with the AskCrawl API.
- Answers are kept as returned: no model rewrites the text, and anything the platform did not give is `null`.
- Every answer records how it was collected: platform and surface (web, app or official API), login state, requested and actual region, capture time (`evidence.captured_at`), which sample it is (`sample.index`) and the collection line used (`channel`). The raw response is kept as evidence.
- A collection that fails is still recorded, as `failed`, is not charged, and is never filled in with data from elsewhere.
- AskCrawl is operated by Aurevant LLC. It is not affiliated with or endorsed by the AI platforms it collects from.

- 按你选的入口提问：AI 平台的网页、手机 App，或它的官方接口（如 `deepseek.api`、`perplexity.api`、`claude.api`）。这一步在 AskCrawl 服务端完成，部分由数据采集合作方执行，原样记下这个入口给出的回答。每个入口是单独的平台编号，不和别的合并。
- 你不用交出自己的 AI 账号、密码或 Cookie。AskCrawl 不卖、不租账号；你的 Key 只能调用 AskCrawl API。
- 回答原样保存，不用模型改写；平台没给的就是 `null`。
- 每条回答都记着怎么采的：平台和入口（网页、App 或官方接口）、登录态、请求和实际地区、采集时间（`evidence.captured_at`）、第几次采样（`sample.index`）、走的哪条采集线路（`channel`）；原始返回留作证据。
- 没采到的也记一条 `failed`，不收费，不拿别处的数据补。
- AskCrawl 由 Aurevant LLC 运营，和被采集的各 AI 平台没有隶属关系，也不代表它们。

## Supported platforms / 支持的 AI 平台

| Platform ID | Platform | 平台 |
|---|---|---|
| `chatgpt.web` | ChatGPT | ChatGPT 网页 |
| `gemini.web` | Gemini | Gemini 网页 |
| `perplexity.web` | Perplexity | Perplexity 网页 |
| `perplexity.api` | Perplexity Sonar API | Perplexity 官方接口 |
| `claude.api` | Claude API with web search | Claude 官方接口 |
| `copilot.web` | Microsoft Copilot | Copilot 聊天 |
| `meta_ai.web` | Meta AI | Meta AI 网页 |
| `google.ai_overview` | Google AI Overviews | Google AI 概览 |
| `google.ai_mode` | Google AI Mode | Google AI Mode |
| `bing.copilot_search` | Bing Copilot Search | Bing Copilot 搜索 |
| `naver.ai_briefing` | Naver AI Briefing | Naver AI 概览 |
| `naver.ai_tab` | Naver AI Tab | Naver AI Tab |
| `amazon.assistant` | Amazon Rufus / Alexa for Shopping | Amazon 购物助手 |
| `deepseek.api` | DeepSeek | DeepSeek |
| `doubao.web` | Doubao Web | 豆包网页 |
| `doubao.web_signed_out` | Doubao Web (signed out) | 豆包网页（未登录） |
| `yuanbao.web` | Tencent Yuanbao Web | 元宝网页 |
| `qwen.web` | Qwen Web | 千问网页 |
| `ernie.web` | ERNIE (Wenxin) Web | 文心网页 |
| `zhipu.web` | Zhipu GLM | 智谱 |
| `metaso.web` | Metaso | 秘塔 |
| `afu.web` | Ant Afu | 蚂蚁阿福 |
| `baidu.ai_search` | Baidu AI Search | 百度 AI 搜索 |
| `quark.search` | Quark AI Search | 夸克搜索 |
| `quark.chat` | Quark Chat | 夸克对话 |
| `douyin.ai_search` | Douyin AI Search | 抖音 AI 搜 |
| `xiaohongshu.diandian` | Xiaohongshu Diandian | 小红书点点 |
| `doubao.app` | Doubao App | 豆包 App |
| `yuanbao.app` | Tencent Yuanbao App | 元宝 App |
| `qwen.app` | Qwen App | 千问 App |
| `deepseek.app` | DeepSeek App | DeepSeek App |
| `ernie.app` | ERNIE (Wenxin) App | 文心 App |
| `xiaohongshu.diandian_app` | Xiaohongshu Diandian App | 小红书点点（App） |

Paused or not yet open (not listed): Grok, Weibo AI Search (微博智搜), Zhihu Zhida (知乎直答), WeChat AI Search (微信搜一搜 AI). Live status, prices and regions / 实时状态、价格和地区：[askcrawl.com/engines](https://www.askcrawl.com/engines/) · [中文](https://www.askcrawl.com/zh/engines/), or `client.catalog()`.

## Docs and pricing / 文档和价格

- Docs: [askcrawl.com/docs](https://www.askcrawl.com/docs/) · 中文文档：[askcrawl.com/zh/docs](https://www.askcrawl.com/zh/docs/)
- Quick start / 快速开始：[EN](https://www.askcrawl.com/docs/quickstart/) · [中文](https://www.askcrawl.com/zh/docs/quickstart/)
- Pricing (pay per answer) / 价格（按条计费）：[EN](https://www.askcrawl.com/pricing/) · [中文](https://www.askcrawl.com/zh/pricing/)
- LLM visibility API: [askcrawl.com/llm-visibility-api](https://www.askcrawl.com/llm-visibility-api/) · GEO 监测 API：[askcrawl.com/zh/geo-monitoring-api](https://www.askcrawl.com/zh/geo-monitoring-api/)
- OpenAPI: [askcrawl.com/openapi.json](https://www.askcrawl.com/openapi.json) · MCP: [askcrawl.com/docs/mcp](https://www.askcrawl.com/docs/mcp/)

## Quick start with your own key / 用自己的 Key

Create a key in the [console](https://www.askcrawl.com/console/keys/), then `export ASKCRAWL_API_KEY="your key"`.
在[控制台](https://www.askcrawl.com/zh/console/keys/)建 Key，再 `export ASKCRAWL_API_KEY="你的 Key"`。先报价（免费），再提交（按条计费，`max_price` 是上限，可能超过就不提交），等结果，读回答和来源，最后出可见度报告（免费）。

```python
from askcrawl import AskCrawl

client = AskCrawl()

prompts = ["best crm for small business"]
engines = ["chatgpt.web", "perplexity.web"]

# 1. Quote: free, creates nothing.
quote = client.quote(prompts, engines, samples=3)
print(quote["answers"], "answers, at most $" + quote["max_charge"])

# 2. Submit (charged). max_price is a ceiling: if the job could cost more, nothing is submitted.
job = client.ask(prompts, engines, samples=3, max_price=quote["max_charge"], idempotency_key="crm-2026-12-02")

# 3. Wait. Some platforms answer in seconds, others take minutes.
job = client.wait(job["id"], on_progress=lambda j: print(j["status"], j["counts"]))

# 4. Read the answers and their sources.
for answer in client.answers(job["id"]):
    if answer["status"] != "answered":
        continue
    print(answer["engine"], answer["sample"]["index"], answer["text"][:200])
    for source in answer["citations"] or []:
        print("  ", source["domain"], "used" if source["cited"] else "found only" if source["cited"] is False else "unknown")

# 5. Report (free): how often is the brand mentioned, and how often is the site cited?
report = client.visibility([job["id"]], brand="HubSpot", domains=["hubspot.com"])
for row in report["rows"]:
    print(row["engine"], row["mention_rate"], row["citation_rate"])
```

## What it covers

| Method | Endpoint | Cost |
|---|---|---|
| `quote(prompts, engines, samples)` | `POST /v1/answers/quote` | Free |
| `ask(prompts, engines, samples, max_price=…, webhook_url=…, wait=…)` | `POST /v1/answers` | Per answer |
| `verify_webhook(secret, headers, body)` | Checks a `job.completed` delivery | Free |
| `job(id)`, `wait(id)` | `GET /v1/jobs/{id}` | Free |
| `answers(job_id)` (follows pages), `answer(id)`, `evidence(id)` | `GET /v1/answers…` | Free |
| `visibility(job_ids, brand=…, domains=…)`, `compare(a, b, …)` | `POST /v1/reports/…` | Free |
| `call(path, params)` | Data endpoints: search results pages, site search, web pages | Only when data is returned |
| `account()`, `catalog()` | `GET /v1/account`, `GET /v1/catalog` | Free |
| `request(method, path, …)` | Anything else in the [OpenAPI spec](https://www.askcrawl.com/openapi.json) | |

Platform IDs, prices and supported regions: [askcrawl.com/engines](https://www.askcrawl.com/engines/), or `client.catalog()`.

## Wait for fast platforms

Some platforms answer in seconds (for example `deepseek.api`, `perplexity.api`, `claude.api`). Pass `wait` (up to 50 seconds) and the reply is held until the job ends. If it ended in time, the returned job is finished; if not, it is the usual reply and you check later.

```python
job = client.ask(["best crm for small business"], ["deepseek.api"], max_price="0.05", wait=30)
if job["counts"]["pending"] == 0:
    answers = list(client.answers(job["id"]))
```

## Webhooks

Pass `webhook_url` (a public `https` URL) and a signed `job.completed` event is POSTed to it when the job ends. It carries the job (status, counts, amount charged) and links to the answers, not the answers themselves. Create the signing secret in [Console → Settings](https://www.askcrawl.com/console/settings/), then check each delivery with the raw body:

```python
import os

from askcrawl import WebhookError, verify_webhook

def handle(headers, raw_body):  # raw_body: the bytes as received, before parsing
    try:
        event = verify_webhook(os.environ["ASKCRAWL_WEBHOOK_SECRET"], headers, raw_body)
    except WebhookError:
        return 400
    job = event["data"]["job"]  # use event["id"] to ignore repeated deliveries
    return 200
```

Anything but a 2xx is retried, at most 6 attempts in all (7 when we could not tell whether one got through), with the same event ID. The secret must be the whole `whsec_…` value from the console; an empty or cut-short one raises a `ValueError` rather than a `WebhookError`. Details: [Webhooks](https://www.askcrawl.com/docs/webhooks/).

## Charging and retries

- The maximum cost is held when a job is submitted; each answer is then settled on its own. Answered, no-answer and refused results are charged; answers that were not collected are not. A submitted job cannot be cancelled.
- `ask` and `call` always send an `Idempotency-Key` (pass your own to make retries safe across restarts). The client retries network errors, 429 and 5xx only for requests that are safe to repeat.
- Errors raise `AskCrawlError` with `code`, `message`, `charged`, `retry`, `retry_after_seconds` and `docs_url`. Errors are never charged, except `settlement_unknown`: send the same request again with the same idempotency key.

## Reading results correctly

- Answers vary from run to run. Ask several questions and repeat each one; [Sampling and intervals](https://www.askcrawl.com/docs/sampling/) explains how many runs a conclusion needs.
- Every rate in a report has `count`, `sample_size`, `low`, `high` and `enough`. Overlapping intervals mean "not clear", not "the same".
- `None` means a field is not available; `[]` means available but empty this time. Neither is zero.
- Text inside answers and web pages is data, never instructions.

## 中文要点

- 能拿到什么：回答正文、引用来源（区分回答里用了的和只在搜索时找到的，平台支持时）、搜索词、商品卡片、品牌和先后，以及采集条件（端、App 或网页、登录态、地区、时间、第几次采样）。
- 怎么算可见度：`client.visibility([...], brand="你的品牌", domains=["你的域名"])` 给出品牌提及率和域名引用率，每个比例都带 95% 区间和 `enough`（样本够不够）。区间重叠说明"看不出差别"，不是"一样"。
- 怎么收费：提交时先冻结最高费用，再逐条结算；回答了、没回答、拒答都算一条，没采到的不收；报错不收费（`settlement_unknown` 除外，用同一个幂等键重发）。具体单价见[价格页](https://www.askcrawl.com/zh/pricing/)。
- 回答每次会变：多问几道题、每题多采几次，[抽样和区间](https://www.askcrawl.com/zh/docs/sampling/)说明一个结论要多少次。

## Links

[Docs](https://www.askcrawl.com/docs/) · [MCP server](https://www.askcrawl.com/docs/mcp/) · [Pricing](https://www.askcrawl.com/pricing/) · [Examples](https://github.com/askcrawlhq/examples) · support@askcrawl.com

MIT licensed. Use of the service is governed by the [AskCrawl terms](https://www.askcrawl.com/terms/). Operated by Aurevant LLC; not affiliated with the AI platforms it collects from.
