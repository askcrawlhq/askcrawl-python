# askcrawl

**AI search visibility / GEO data API for Python.** One API to get real answers, cited sources and brand mentions from ChatGPT, Perplexity, Gemini, Google AI Overviews and AI Mode, Copilot, Claude, DeepSeek, Doubao (豆包), Tencent Yuanbao (元宝), Qwen (千问), ERNIE (文心), Baidu AI Search, Quark, Xiaohongshu Diandian and more, with repeated samples and saved evidence.

**AI 可见度 / GEO 数据 API 的 Python 客户端。** 一个接口拿到 ChatGPT、Perplexity、Gemini、Google AI 概览、Copilot、Claude、DeepSeek、豆包、元宝、千问、文心、百度 AI 搜索、夸克、小红书点点等 AI 平台的真实回答、引用来源和品牌提及；同一问题可多次采样，每条回答留证据。

Use it for: GEO (generative engine optimization) monitoring, AI brand monitoring and share of voice, LLM citation tracking, collecting (scraping) AI answers from the ChatGPT website or the Doubao / DeepSeek / Yuanbao apps when there is no official answer API.
适合：GEO 监测、AI 搜索里的品牌曝光和竞品份额、AI 引用来源追踪，以及没有官方接口时采集豆包、DeepSeek App、元宝、千问等的回答（"豆包 API""DeepSeek 回答接口"）。

```bash
pip install askcrawl
```

No dependencies; Python 3.9+. 无依赖，Python 3.9+。

## Try it now, no sign-up / 先试，不用注册

`ac_DEMO-public-samples-no-charge` is a public demo key: it never collects or charges, and always returns one finished demo job holding a real saved answer from each open platform, in the live response format.
`ac_DEMO-public-samples-no-charge` 是公开演示 Key：不采集、不收费，不管提交什么都返回同一个已完成的演示任务，里面是每个开放端一条真实采集的样例，格式和正式接口一样。

```python
from askcrawl import AskCrawl
client = AskCrawl(api_key="ac_DEMO-public-samples-no-charge")
job = client.ask(["best crm for small business"], ["chatgpt.web", "deepseek.app", "doubao.app"], max_price="0.05")
for answer in client.answers(job["id"]):
    print(answer["engine"], answer["prompt"], [c["domain"] for c in answer["citations"] or []][:3])
```

Real output (first lines, run on 2026-12-06):
真实输出（节选，2026-12-06 运行）：

```text
chatgpt.web Which running shoes are best for flat feet? ['runnersworld.com', 'runrepeat.com', 'fleetfeet.com']
perplexity.web What is the best CRM software for small businesses? ['toolrankers.com', 'fitsmallbusiness.com', 'wise.com']
google.ai_overview What is the best CRM software for small businesses? ['reddit.com', 'uschamber.com', 'zoho.com']
deepseek.api 适合小户型的扫地机器人推荐哪款？ ['jd.zol.com.cn', 'jd.zol.com.cn', 'theverge.com']
doubao.web 中小企业用什么CRM软件比较好？ ['iesdouyin.com', 'iesdouyin.com', 'iesdouyin.com']
yuanbao.web 扁平足适合穿什么跑步鞋？ ['health.people.com.cn', 'bhca.org.cn', 'ctyeh.com']
baidu.ai_search 适合小户型的扫地机器人推荐哪款？ ['zhuanlan.zhihu.com', 'baijiahao.baidu.com', 'bilibili.com']
deepseek.app 敏感肌用什么防晒霜比较好？ ['ubeauty.com.hk', 'cloud.kepuchina.cn', 'zhuanlan.zhihu.com']
```

One answer from the same demo job (`client.answer("00000000-0000-4000-8000-0000000de31f")`), shortened: the text is cut, 2 of 13 sources are shown, and some fields (mostly `null` ones) are left out.
同一演示任务里的一条回答，已删减：正文截短，13 个来源只列 2 个，省略了部分字段（大多是 `null`）。

```json
{
  "id": "00000000-0000-4000-8000-0000000de31f",
  "engine": "deepseek.app",
  "prompt": "敏感肌用什么防晒霜比较好？",
  "sample": { "index": 1, "of": 1 },
  "status": "answered",
  "search_triggered": true,
  "text": "敏感肌选防晒，核心原则是**优先选纯物理防晒**（成分主要为氧化锌、二氧化钛），并避开酒精、香精及刺激性防腐剂。…",
  "citations": [
    { "position": 1, "url": "https://ubeauty.com.hk/beauty/skincare/20106042#1", "domain": "ubeauty.com.hk", "site_name": "U Beauty 美容資訊網站", "cited": true },
    { "position": 2, "url": "https://cloud.kepuchina.cn/h5/detail?id=7520575235934474240", "domain": "cloud.kepuchina.cn", "title": "图文详情——科普中国资源服务", "site_name": "科普中国", "cited": true }
  ],
  "conditions": { "surface": "app", "thinking": false },
  "channel": { "id": "sample", "tier": "basic", "fallback": false },
  "evidence": { "raw": true, "html": false, "screenshot": false, "captured_at": "2026-11-29T14:40:37Z" }
}
```

`cited: true` means the source was used in the answer; `false` means it was only found while searching. With a real key, `channel` names the collection line and `conditions` records surface, login state and region.
`cited: true` 表示回答里用了这个来源，`false` 表示只在搜索时找到。用正式 Key 时，`channel` 写明走的哪条采集线路，`conditions` 记下端、登录态和地区。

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
