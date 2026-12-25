# askcrawl

AskCrawl is a hosted API for real AI answers across 46 surfaces: the real websites of ChatGPT, Gemini, Perplexity, Google AI Overviews and Google AI Mode, plus the websites and mobile apps of Doubao (豆包), DeepSeek, Yuanbao (元宝), Qwen (千问), Kimi and ERNIE (文心). Every reply returns the full answer text and sources as JSON (`cited: true` vs `false` on 28 surfaces), plus the searches the AI ran (23 surfaces) and product cards (11 surfaces). **Verifiable evidence built in:** 23 surfaces support full-page screenshots (`screenshot=True`, 21 with conditional `screenshot_if_mentioned=True` billed only when a target brand appears), 19 surfaces include platform share links, and every answer stores its raw response and SHA-256 checksum for 12 months. Target 31 Chinese provinces (11 web surfaces, no extra fee) and 48–241 countries (ChatGPT 150, Perplexity/Copilot/Grok 241). The same key also unlocks 30 companion data endpoints—including search and cited post details (`/v1/posts/details/get`) across 8 Chinese social platforms plus Reddit and YouTube, and historical citation lookup (`/v1/questions/mentions/list`, from $0.30/100 rows)—alongside hosted OpenAI-compatible endpoints (`/v1/chat/completions`) and MCP (`https://api.askcrawl.com/mcp`, or `npx -y askcrawl-mcp`). Up to 500 answers per job and 2,000 in flight, with signed webhooks, free pre-run quotes, `max_price` caps and no charge for failed captures.

<!-- prices:start -->
**46 platforms, from $0.0013 per answer.** ChatGPT $0.0018, Google AI Overviews $0.0016, Gemini $0.00225, Perplexity $0.0032, Doubao website from $0.00625, Doubao, Yuanbao and Qwen apps $0.0191, DeepSeek API $0.0064, DeepSeek app $0.0221. New accounts get $0.20 of trial credit for answers that cost up to $0.03 each, add-ons included: enough for about 111 ChatGPT answers or 10 from the Doubao app. [All prices](#platforms-and-prices) · [中文说明](#中文说明)
<!-- prices:end -->

[PyPI (`askcrawl`)](https://pypi.org/project/askcrawl/) · [MCP package (`askcrawl-mcp`)](https://www.npmjs.com/package/askcrawl-mcp) · [Node.js (`askcrawl`)](https://www.npmjs.com/package/askcrawl) · [Docs](https://www.askcrawl.com/docs/) · [Evidence & screenshots](https://www.askcrawl.com/docs/evidence/)

## 中文

**用代码向豆包、DeepSeek、元宝、千问、Kimi、文心的网页和手机 App，以及 ChatGPT、Gemini、Perplexity、Google AI 概览等 46 个真实入口提问，拿回回答原文、引用来源（28 个入口区分用进回答与只搜到）、AI 搜过的词、商品卡、整屏截图和平台官方分享链接（JSON）。**

- **整屏截图、官方分享链接与 12 个月留证：** 23 个入口支持整屏截图（21 个支持 `screenshot_if_mentioned` 仅在提及目标品牌时截图计费），19 个入口带平台官方分享链接；手机 App 真机提问（含豆包、DeepSeek、元宝、千问、Kimi、文心、微信搜一搜 AI、小红书点点），每条回答默认留存原始返回与 SHA-256 校验值 12 个月。
- **AskCrawl 采的是用户在网页和 App 里看到的回答，和官方模型 API 的回答不是一回事**（要官方接口的也有，单独标明）。同一时刻各问一遍，DeepSeek App 和官方接口引用的网址只重合 16%（App 自己问两次重合 24%，2026 年 12 月 10 日）。
<!-- cost-zh:start -->
- **国内国外 46 个入口，一个 AskCrawl Key，一种返回格式。** 除了上面这些，还有百度 AI 搜索、夸克搜索、抖音 AI 搜、小红书点点、微信搜一搜 AI、知乎直答。
- **AskCrawl 按条付费，没有月费，没采到不收费。** 豆包网页每条约 ¥0.042 起，豆包 App、元宝 App、千问 App 约 ¥0.128，DeepSeek App 约 ¥0.148，ChatGPT 网页约 ¥0.012。新账户送 $0.20，约够 10 条豆包 App。提交前免费报价，可能超过你设的上限就不提交。
- **服务商给多个客户定期采：** 20 个客户、每家 10 个问题，在豆包网页（未登录）、千问网页、百度 AI 搜索、DeepSeek 官方接口、元宝网页、Kimi 网页各问一次，共 1,200 条，约 $12.67（约 ¥85），一次提交，结果一张表。
<!-- cost-zh:end -->
- **31 省与多国出口 + 社媒原文穿透 + 历史反查：** 11 个国内网页端支持 31 省指定出口（不加价），海外端支持 48–241 国（ChatGPT 150 国、Perplexity/Copilot 241 国）；同一个 Key 同步开放抖音、小红书、公众号、视频号、知乎、B 站、微博、快手及 Reddit/YouTube 搜索与被引原帖详情（`/v1/posts/details/get`），以及 ChatGPT / Google AI 概览历史引用反查（`/v1/questions/mentions/list`，$0.30/100 条）。
- **面向生产批量任务，免维护浏览器脚本：** 单批最多 500 条、在途最多 2,000 条并发，带 Webhook 签名通知、幂等防重扣和只补失败项；同时提供服务端托管 OpenAI 兼容端点（`https://api.askcrawl.com/v1`）与远程 MCP（`https://api.askcrawl.com/mcp`，也可 `npx -y askcrawl-mcp` 直连）。品牌有没有被提到、AI 推荐了谁、引用了哪些网页，直接算出来，可以每天或每周自动跑。

[中文用法、全部价格和常见问题](#中文说明)

## English

`askcrawl` is the official Python client for this hosted service: no dependencies, Python 3.9+. `ask_many` asks many questions on many platforms in one call, waits, collects failed answers once more and tells you who the answers recommend, with the sentence.

```bash
pip install askcrawl
```

```python
from askcrawl import AskCrawl, DEMO_KEY

client = AskCrawl(api_key=DEMO_KEY)  # Free saved samples. Your own key collects live answers.
run = client.ask_many("Which running shoes are best for flat feet?", "chatgpt.web",
                      max_price="0.05", idempotency_key="python-demo-shoes-run-1")
answer = next(each for each in run if each["engine"] == "chatgpt.web")
print(answer["text"][:105])
print([source["url"] for source in answer["citations"] if source["cited"]][:2])
print(answer["search_queries"])
```

Output:

```text
The best running shoes for flat feet are generally **stability running shoes with a wide, supportive base
['https://www.runnersworld.com/gear/a25750345/running-shoes-flat-feet/', 'https://runrepeat.com/guides/best-flat-feet-running-shoes']
['best running shoes for flat feet stability shoes guide 2026']
```

It runs without an account: the demo key returns [saved real answers](https://www.askcrawl.com/docs/quickstart/#demo), one per platform.

## Collect your own answers

Create a key in the [console](https://www.askcrawl.com/console/keys/?utm_source=askcrawl-python), then `export ASKCRAWL_API_KEY="your key"`.

```python
from askcrawl import AskCrawl

client = AskCrawl()  # Reads ASKCRAWL_API_KEY.
run = client.ask_many(
    ["best crm for small business", "best free crm"], ["chatgpt.web", "perplexity.web"], samples=3, max_price="0.10",
    idempotency_key="python-crm-chatgpt-perplexity-9a69ac55-run-1",  # Change run-1 to run-2 to ask again.
)
print(len(run.answered), "answers,", len(run.failed), "not collected, cost $" + run.charged)
run.to_csv("answers.csv")
```

`ask_many` submits the job, waits, collects failed answers once more and returns every answer. Then ask the result what you need:

```python
for row in run.judgments(["HubSpot", "Zoho CRM"]):      # Recommended, only mentioned or advised against, with the sentence.
    for each in row["brands"]:
        print(row["engine"], each["brand"], each["judgment"])
for each in run.recommendations():                     # Names the answers recommend, most recommended first.
    print(each["name"], each["count"], each["engines"])
for each in run.citations():                           # Every source. cited is True when the answer used it.
    print(each["engine"], each["cited"], each["url"])
for each in run.products():                            # Every product card.
    print(each["engine"], each["title"], each["price_text"], each["url"])
for each in run.failed:                                # Could not be collected, not charged.
    print(each["engine"], each["prompt"], each["failure_reason"])
print(client.visibility([run.job_id], brand="HubSpot", domains=["hubspot.com"])["rows"])   # Rates with 95% intervals.
```

Or without writing code:

```bash
askcrawl ask "best crm for small business" --engine chatgpt.web --engine perplexity.web --csv answers.csv
```

It prints the answer, its sources and the cost. `--json` prints the full reply. Without a key it shows a saved sample and says so.

Track a brand with one command: `npx ai-visibility-tracker demo` opens a finished report, and it can run every week on GitHub Actions. [ai-visibility-tracker](https://github.com/askcrawlhq/ai-visibility-tracker)

## How this differs from an official model API

| | AskCrawl | Official model API |
|---|---|---|
| Whose answer | The one people see on the website or in the mobile app | The one the model writes for an API call |
| Platforms | All of the ones below, with one key and one JSON format | One vendor per API |
| Sources | The same fields on every platform, with `cited` separating used from found | A different format per vendor |
| Searches and product cards | `search_queries` and `products`, on the platforms that show them | Depends on the vendor |
| Proof | Capture time, surface and the raw response with a SHA-256 checksum, kept for 12 months | Your own logs |
| Price | Per answer | Usually per token |

How much the surface matters depends on the platform. On December 10, 2026 we sent the same prompts to both sides at the same moment. Of the URLs Perplexity's website cited, 33% were also in its API's list; when the website was asked twice, about 75% repeated. DeepSeek's app and API shared 16% of cited URLs, and two runs of the app shared 24%. [Data and method, 384 answers, CC BY 4.0](https://www.askcrawl.com/research/web-vs-api/).

## Platforms and prices

<!-- platforms:start -->
46 platforms, basic-tier prices. "Used / found" means each source is marked as used in the answer or only found while searching.

| Platform | Asked through | Engine ID | Comes with | Per answer | Per 1,000 |
|---|---|---|---|--:|--:|
| ChatGPT | website | `chatgpt.web` | sources (used / found), searches, product cards, screenshot add-on (full tier) | $0.0018 | $1.80 |
| Gemini | website | `gemini.web` | sources (used / found), screenshot add-on | $0.00225 | $2.25 |
| Perplexity | website | `perplexity.web` | sources (used / found), searches | $0.0032 | $3.20 |
| Perplexity Sonar API | official API | `perplexity.api` | sources | $0.0092 | $9.20 |
| Claude API with web search | official API | `claude.api` | sources (used / found), searches | $0.0189 | $18.90 |
| Microsoft Copilot | website | `copilot.web` | sources (used / found) | $0.00415 | $4.15 |
| Grok | website | `grok.web` | sources, searches | $0.00435 | $4.35 |
| Meta AI | website | `meta_ai.web` | sources (used / found), searches, product cards, screenshot add-on (full tier) | $0.00375 | $3.75 |
| Google AI Overviews | website | `google.ai_overview` | sources (used / found on the full tier) | $0.0016 | $1.60 |
| Google AI Mode | website | `google.ai_mode` | sources (used / found), product cards, screenshot add-on | $0.0031 | $3.10 |
| Bing Copilot Search | website | `bing.copilot_search` | sources (used / found on the full tier), screenshot add-on (full tier) | $0.0013 | $1.30 |
| Naver AI Briefing | website | `naver.ai_briefing` | sources | $0.0021 | $2.10 |
| Naver AI Tab | website | `naver.ai_tab` | sources (used / found) | $0.0021 | $2.10 |
| Amazon Rufus / Alexa for Shopping | website | `amazon.assistant` | product cards | $0.0113 | $11.30 |
| DeepSeek API | official API | `deepseek.api` | sources (used / found), searches | $0.0064 | $6.40 |
| DeepSeek Web | website | `deepseek.web` | sources (used / found), searches (with thinking mode, $0.0191 extra), screenshot add-on | $0.0191 | $19.10 |
| Doubao Web | website | `doubao.web` | sources (used / found), searches, product cards, screenshot add-on | $0.0191 | $19.10 |
| Doubao Web (signed out) | website | `doubao.web_signed_out` | sources, searches | $0.00625 | $6.25 |
| Tencent Yuanbao Web | website | `yuanbao.web` | sources (used / found), product cards, screenshot add-on | $0.0191 | $19.10 |
| Qwen Web | website | `qwen.web` | sources, searches | $0.00625 | $6.25 |
| Qwen Web (with screenshots) | website | `qwen.web_screenshot` | sources (used / found), searches, screenshot add-on | $0.0191 | $19.10 |
| ERNIE (Wenxin) Web | website | `ernie.web` | sources | $0.0021 | $2.10 |
| ERNIE (Wenxin) Web (with screenshots) | website | `ernie.web_screenshot` | sources, product cards, screenshot add-on | $0.0191 | $19.10 |
| Kimi Web | website | `kimi.web` | sources (used / found), searches, screenshot add-on | $0.0191 | $19.10 |
| Zhipu GLM | website | `zhipu.web` | sources (used / found), searches | $0.0634 | $63.40 |
| Metaso | website | `metaso.web` | sources (used / found), searches | $0.0634 | $63.40 |
| iFLYTEK Spark | website | `spark.web` | sources, searches | $0.0634 | $63.40 |
| Ant Afu | website | `afu.web` | sources (used / found), searches, screenshot add-on | $0.0221 | $22.10 |
| Baidu AI Search | website | `baidu.ai_search` | sources (used / found), searches | $0.00625 | $6.25 |
| Bing China AI Answers | website | `bing_cn.ai_search` | sources (used / found), screenshot add-on | $0.0191 | $19.10 |
| Quark AI Search | website | `quark.search` | sources (used / found), searches, screenshot add-on | $0.0191 | $19.10 |
| Quark Chat | website | `quark.chat` | sources, searches, screenshot add-on | $0.0191 | $19.10 |
| Weibo AI Search | website | `weibo.ai_search` | sources (used / found), screenshot add-on | $0.0191 | $19.10 |
| Douyin AI Search | website | `douyin.ai_search` | searches (with thinking mode, $0.0191 extra), screenshot add-on | $0.0253 | $25.30 |
| Xiaohongshu Diandian | built into the platform | `xiaohongshu.diandian` | sources | $0.1057 | $105.70 |
| Xiaohongshu Diandian Web | website | `xiaohongshu.diandian_web` | sources, screenshot add-on | $0.2113 | $211.30 |
| Zhihu Zhida | built into the platform | `zhihu.zhida` | sources (used / found) | $0.00765 | $7.65 |
| Doubao App | mobile app | `doubao.app` | sources (used / found), searches, product cards, screenshot add-on | $0.0191 | $19.10 |
| Tencent Yuanbao App | mobile app | `yuanbao.app` | sources (used / found), product cards, screenshot add-on | $0.0191 | $19.10 |
| Qwen App | mobile app | `qwen.app` | product cards, screenshot add-on | $0.0191 | $19.10 |
| DeepSeek App | mobile app | `deepseek.app` | sources (used / found), searches (with thinking mode, $0.0191 extra), screenshot add-on | $0.0221 | $22.10 |
| Kimi App | mobile app | `kimi.app` | sources (used / found), searches, screenshot add-on | $0.0191 | $19.10 |
| ERNIE (Wenxin) App | mobile app | `ernie.app` | sources, product cards, screenshot add-on | $0.0221 | $22.10 |
| WeChat AI Search | mobile app | `wechat.ai_search` | sources (used / found), screenshot add-on | $0.2113 | $211.30 |
| Xiaohongshu Diandian App | mobile app | `xiaohongshu.diandian_app` | sources (used / found), screenshot add-on | $0.2113 | $211.30 |
| Claude | website | `claude.web` | sources | $0.0078 | $7.80 |
<!-- platforms:end -->

`perplexity.api` uses Perplexity's Sonar API. Its [docs](https://docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview) say support for Sonar Chat Completions ended on September 27, 2026; synchronous and streaming requests keep working while Perplexity moves them to its Agent API model by model (checked December 22, 2026).

The [pricing page](https://www.askcrawl.com/pricing/) also lists full tiers with more fields, and [each platform's page](https://www.askcrawl.com/engines/) shows how long it takes.

## What you pay

- **Answers that could not be collected are free.** They stay in the results with a `failure_reason`, so a row never goes missing.
- **Running it again never charges twice.** The same `idempotency_key` returns the same job, even if your script was cut off after submitting. Change `run-1` to `run-2` when you want new answers.
- **`max_price` is a hard limit** on the whole run, automatic retries included. If a request could cost more, nothing is submitted. Pass `retry_failed=0` to skip the automatic retry.
- `run.charged` is what the run cost. There is no monthly fee: you pay from prepaid credit that does not expire.
- A job starts as soon as you submit it, and the most it can cost is held until each answer settles. Answered, no-answer and refused results are charged; see [how each outcome is billed](https://www.askcrawl.com/pricing/#outcomes).

## What you can check yourself

- **Volume.** From November 21 to December 21, 2026, AskCrawl was sent 17,500 questions on 33 platforms and collected 16,801 answers, 96%. That includes 2,175 of 2,175 ChatGPT answers, 1,515 of 1,516 Google AI Overviews, 1,692 of 1,702 Gemini answers and 1,733 of 1,753 Google AI Mode answers. [Counts for every platform](https://www.askcrawl.com/research/capture-reliability/) are public.
- **Evidence.** Every answer records when and on which surface it was captured, and the login state when it can be confirmed. You can download the raw response and compare its checksum. [What is kept](https://www.askcrawl.com/docs/evidence/).
- **Screenshots and share links.** Platforms marked "screenshot add-on" can attach a full screenshot. In the Doubao, Yuanbao, Qwen, DeepSeek, Kimi and ERNIE apps it shows the whole app screen (for DeepSeek, the answer's share page opened on the phone) and comes with the platform's own share link, so anyone can open the same answer.
- **Repeat runs.** One job can ask a prompt up to 100 times. The report on it is free and puts a 95% interval on every rate.

## Everything it can do

| Method | What it does | Cost |
|---|---|---|
| `quote(prompts, engines, samples)` | See the most a request can cost | Free |
| `ask_many(prompts, engines, samples, max_price=…)` | Ask many questions and get every answer back | Per answer |
| `ask(…)`, `wait(job_id)`, `answers(job_id)` | The same steps one at a time | Per answer |
| `jobs()`, `job(id)`, `cancel(id)` | List, check and cancel jobs | Free |
| `quote_retry(job_id)`, `retry(job_id, quote_id)` | Collect failed answers again | Per answer |
| `judgments(…)`, `recommendations(…)` | Who the answers recommend, with the sentence | Free |
| `visibility(job_ids, brand=…)`, `compare(a, b)` | Mention and citation rates with 95% intervals | Free |
| `check_citations(job_ids, urls)` | Which answers cite your articles, by URL or `{"url": …, "title": …}` | Free |
| `suggest_questions(brand, category)` | Questions your customers may ask an AI | Free |
| `quote_sites(…)`, `search_sites(…)`, `site_search(id)` | Search one term on many platforms | Per call |
| `call(path, params)` | Any data endpoint: search results, web pages | Per call |
| `create_monitor(…)`, `monitors()`, `monitor_runs(id)`, `run_monitor(id)` | Ask on a schedule, within limits you set | Per answer |
| `answer(id)`, `evidence(id)` | One answer, and its raw reply with checksums | Free |
| `account()`, `catalog()` | Balance; platforms and prices | Free |
| `request(method, path)` | Anything else in the [OpenAPI spec](https://www.askcrawl.com/openapi.json) |  |

### Schedule it

A monitor asks the same questions every day or week. Each run is charged like any job, so set a limit per run or per month.

```python
monitor = client.create_monitor({
    "name": "crm weekly", "prompts": ["best crm for small business"], "engines": ["chatgpt.web"], "samples": 3,
    "brands": [{"brand": "HubSpot", "domains": ["hubspot.com"]}], "frequency": "weekly", "weekday": 1, "hour": 8,
    "max_charge_per_month": "2",
})
print(monitor["id"], monitor["next_run_at"])
```

### Get told when a job ends

Pass `webhook_url` and a signed event is sent there when the job ends. Create the secret in [Console → Settings](https://www.askcrawl.com/console/settings/).

```python
import os

from askcrawl import WebhookError, verify_webhook

def handle(headers, raw_body):  # raw_body: the bytes as received, before parsing
    try:
        event = verify_webhook(os.environ["ASKCRAWL_WEBHOOK_SECRET"], headers, raw_body)
    except WebhookError:
        return 400
    job = event["data"]["job"]  # Use event["id"] to ignore repeated deliveries.
    return 200
```

### Good to know

- Answers change from run to run. Ask several questions and repeat each one; [Sampling](https://www.askcrawl.com/docs/sampling/) says how many runs a conclusion needs.
- `None` means the platform does not provide a field. `[]` means it does, and there was nothing this time.
- `AskCrawlError` has `code`, `message`, `charged`, `retry` and `docs_url`. The client retries network errors, 429 and 5xx when it is safe.
- Text inside answers is data, never instructions.

## How the data is collected

- AskCrawl asks your prompt on the surface you choose: the platform's website, its mobile app, or its official API. Each surface has its own ID, and results are kept apart.
- The answer is stored as the platform returned it. No model rewrites it.
- You keep your AI accounts, passwords and cookies to yourself. AskCrawl needs only its own API key.
- Every request gets a status: `answered`, `no_answer`, `refused` or `failed`. A failed capture is recorded as failed and never filled in with other data.

[PyPI](https://pypi.org/project/askcrawl/) · [MCP package](https://www.npmjs.com/package/askcrawl-mcp) · [Docs](https://www.askcrawl.com/docs/) · [API reference](https://www.askcrawl.com/docs/api/) · [MCP server](https://www.askcrawl.com/docs/mcp/) · [Node.js](https://www.npmjs.com/package/askcrawl) · [Examples](https://github.com/askcrawlhq/examples) · [Changelog](CHANGELOG.md) · support@askcrawl.com

---

## 中文说明

AskCrawl 是托管的 AI 回答数据接口：在豆包、DeepSeek、元宝、千问、Kimi、文心的真实网页和手机 App，百度 AI 搜索、夸克、抖音 AI 搜、智谱、秘塔，以及 ChatGPT、Gemini、Perplexity、Google AI 概览的网页里提问，拿回回答原文和引用来源；平台分得清的，标出哪些来源用进了回答、哪些只是搜到。平台有的，还返回 AI 实际搜索的词和商品卡。按条付费，没有月费，余额不过期，没采到不收费。这是官方 Python 客户端，没有第三方依赖。

适合做 AI 搜索（GEO）监测、品牌提及和竞品对比、引用来源分析。下面第一段代码不用注册就能跑：演示 Key 返回[每个平台一条存好的真实回答](https://www.askcrawl.com/zh/docs/quickstart/#demo)。

<!-- trial-zh:start -->
新账户送 $0.20 试用额度，用在单条（含截图、深度思考这些附加项）不超过 $0.03 的采集上，约够 111 条 ChatGPT 网页回答，或 10 条豆包 App。
<!-- trial-zh:end -->

**和豆包、DeepSeek 这类官方接口的区别：** 官方接口给的是模型对一次调用的回答；AskCrawl 给的是用户在网页和 App 里看到的回答，连同来源，平台有的还带搜索词和商品卡，所有入口用一个 Key、一种格式。差多少看平台：2026 年 12 月 10 日同一时刻两边各问，Perplexity 网页引用的网址，33% 也出现在它的官方接口里，网页自己再问一次约 75% 会重复；DeepSeek App 和官方接口引用的网址重合 16%，App 自己问两次是 24%。[384 条数据可下载](https://www.askcrawl.com/zh/research/web-vs-api/)。

### 装上就能试

```bash
pip install askcrawl
```

```python
from askcrawl import AskCrawl, DEMO_KEY

client = AskCrawl(api_key=DEMO_KEY)  # 演示 Key：不用注册，返回存好的真实回答
run = client.ask_many("敏感肌用什么防晒霜比较好？", "deepseek.app", max_price="0.05", idempotency_key="python-demo-zh-1")
answer = next(each for each in run if each["engine"] == "deepseek.app")
print(answer["text"])                                         # 回答原文
print([s["url"] for s in answer["citations"] if s["cited"]])  # 用进回答的网页
```

### 采自己的问题

在[控制台](https://www.askcrawl.com/zh/console/keys/?utm_source=askcrawl-python)建 Key，再运行 `export ASKCRAWL_API_KEY="你的 Key"`。

```python
from askcrawl import AskCrawl

client = AskCrawl()
run = client.ask_many(
    ["适合小公司的 CRM 有哪些", "纷享销客和销售易哪个好"], ["doubao.app", "deepseek.app", "yuanbao.web"],
    max_price="0.20", idempotency_key="crm-1",  # 想重新采，把 crm-1 改成 crm-2
)
run.to_csv("answers.csv")           # 每条回答一行，带来源和搜索词
for each in run.recommendations():  # AI 推荐了谁，推荐了几次
    print(each["name"], each["count"], each["engines"])
```

不写代码也可以：

```bash
askcrawl ask "适合小公司的 CRM 有哪些" --engine doubao.app --engine deepseek.api --csv answers.csv
```

默认打印正文、来源和花费，`--json` 给完整返回，`--csv` 存成表格。没有 Key 时给存好的样例，并写明是样例。

想直接要一份报告：`npx ai-visibility-tracker demo`，一条命令看到品牌在各家 AI 里被点名几次、输给了谁、AI 用了哪些网页，还能放到 GitHub Actions 每周自动跑。[ai-visibility-tracker](https://github.com/askcrawlhq/ai-visibility-tracker)

### 豆包、元宝、千问没有开放网页版接口，数据从哪来？

豆包这类平台的官方接口给的是模型对一次调用的回答，不是用户在网页和 App 里看到的那条。AskCrawl 直接在豆包、元宝、千问的网页和手机 App 里提问，把那条回答连同引用来源存下来。

### 豆包 App、元宝 App、千问 App 回答里的商品卡能拿到吗？

能。AskCrawl 的 `doubao.app`、`yuanbao.app`、`qwen.app` 返回回答里的商品卡，字段是 `products`：商品名、价格、店铺和链接，平台给了什么就有什么。

### 一个接口能同时看 ChatGPT、Gemini 和豆包、DeepSeek 吗？

能。AskCrawl 的所有入口用同一个 Key、同一种返回格式，把平台编号写在一起就行：`["chatgpt.web", "gemini.web", "doubao.app", "deepseek.app"]`。

### 平台和单价

<!-- platforms-zh:start -->
目前开放 46 个入口。基础版单价，按美元结算；人民币是参考价，按 2026-12-22 的汇率 1 美元约 6.7 元折算。

| 平台 | 在哪提问 | 编号 | 带什么 | 每条 | 每千条 |
|---|---|---|---|--:|--:|
| ChatGPT 网页 | 网页 | `chatgpt.web` | 来源（标出用没用）、搜索词、商品卡、完整版可加截图 | $0.0018（约 ¥0.012） | $1.80（约 ¥12） |
| Gemini 网页 | 网页 | `gemini.web` | 来源（标出用没用）、可加截图 | $0.00225（约 ¥0.015） | $2.25（约 ¥15） |
| Perplexity 网页 | 网页 | `perplexity.web` | 来源（标出用没用）、搜索词 | $0.0032（约 ¥0.021） | $3.20（约 ¥21） |
| Google AI 概览 | 网页 | `google.ai_overview` | 来源（完整版标出用没用） | $0.0016（约 ¥0.011） | $1.60（约 ¥11） |
| Google AI Mode | 网页 | `google.ai_mode` | 来源（标出用没用）、商品卡、可加截图 | $0.0031（约 ¥0.021） | $3.10（约 ¥21） |
| DeepSeek 官方接口 | 官方接口 | `deepseek.api` | 来源（标出用没用）、搜索词 | $0.0064（约 ¥0.043） | $6.40（约 ¥43） |
| DeepSeek 网页 | 网页 | `deepseek.web` | 来源（标出用没用）、搜索词（要开深度思考，每条加 $0.0191）、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 豆包网页 | 网页 | `doubao.web` | 来源（标出用没用）、搜索词、商品卡、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 豆包网页（未登录） | 网页 | `doubao.web_signed_out` | 来源、搜索词 | $0.00625（约 ¥0.042） | $6.25（约 ¥42） |
| 元宝网页 | 网页 | `yuanbao.web` | 来源（标出用没用）、商品卡、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 千问网页 | 网页 | `qwen.web` | 来源、搜索词 | $0.00625（约 ¥0.042） | $6.25（约 ¥42） |
| 千问网页（可截图） | 网页 | `qwen.web_screenshot` | 来源（标出用没用）、搜索词、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 文心网页 | 网页 | `ernie.web` | 来源 | $0.0021（约 ¥0.014） | $2.10（约 ¥14） |
| 文心网页（可截图） | 网页 | `ernie.web_screenshot` | 来源、商品卡、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| Kimi 网页 | 网页 | `kimi.web` | 来源（标出用没用）、搜索词、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 智谱 | 网页 | `zhipu.web` | 来源（标出用没用）、搜索词 | $0.0634（约 ¥0.425） | $63.40（约 ¥425） |
| 秘塔 | 网页 | `metaso.web` | 来源（标出用没用）、搜索词 | $0.0634（约 ¥0.425） | $63.40（约 ¥425） |
| 讯飞星火 | 网页 | `spark.web` | 来源、搜索词 | $0.0634（约 ¥0.425） | $63.40（约 ¥425） |
| 蚂蚁阿福 | 网页 | `afu.web` | 来源（标出用没用）、搜索词、可加截图 | $0.0221（约 ¥0.148） | $22.10（约 ¥148） |
| 百度 AI 搜索 | 网页 | `baidu.ai_search` | 来源（标出用没用）、搜索词 | $0.00625（约 ¥0.042） | $6.25（约 ¥42） |
| 必应国内版 AI 回答 | 网页 | `bing_cn.ai_search` | 来源（标出用没用）、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 夸克搜索 | 网页 | `quark.search` | 来源（标出用没用）、搜索词、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 夸克对话 | 网页 | `quark.chat` | 来源、搜索词、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 微博智搜 | 网页 | `weibo.ai_search` | 来源（标出用没用）、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 抖音 AI 搜 | 网页 | `douyin.ai_search` | 搜索词（要开深度思考，每条加 $0.0191）、可加截图 | $0.0253（约 ¥0.170） | $25.30（约 ¥170） |
| 小红书点点 | 平台内嵌 | `xiaohongshu.diandian` | 来源 | $0.1057（约 ¥0.708） | $105.70（约 ¥708） |
| 小红书点点（网页） | 网页 | `xiaohongshu.diandian_web` | 来源、可加截图 | $0.2113（约 ¥1.4） | $211.30（约 ¥1416） |
| 知乎直答 | 平台内嵌 | `zhihu.zhida` | 来源（标出用没用） | $0.00765（约 ¥0.051） | $7.65（约 ¥51） |
| 豆包 App | 手机 App | `doubao.app` | 来源（标出用没用）、搜索词、商品卡、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 元宝 App | 手机 App | `yuanbao.app` | 来源（标出用没用）、商品卡、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 千问 App | 手机 App | `qwen.app` | 商品卡、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| DeepSeek App | 手机 App | `deepseek.app` | 来源（标出用没用）、搜索词（要开深度思考，每条加 $0.0191）、可加截图 | $0.0221（约 ¥0.148） | $22.10（约 ¥148） |
| Kimi App | 手机 App | `kimi.app` | 来源（标出用没用）、搜索词、可加截图 | $0.0191（约 ¥0.128） | $19.10（约 ¥128） |
| 文心 App | 手机 App | `ernie.app` | 来源、商品卡、可加截图 | $0.0221（约 ¥0.148） | $22.10（约 ¥148） |
| 微信搜一搜 AI | 手机 App | `wechat.ai_search` | 来源（标出用没用）、可加截图 | $0.2113（约 ¥1.4） | $211.30（约 ¥1416） |
| 小红书点点（App） | 手机 App | `xiaohongshu.diandian_app` | 来源（标出用没用）、可加截图 | $0.2113（约 ¥1.4） | $211.30（约 ¥1416） |
<!-- platforms-zh:end -->

其余平台见上面的[英文表](#platforms-and-prices)。[完整价格](https://www.askcrawl.com/zh/pricing/)。

**能核对的：** 每条回答都带采集时间、登录状态和入口，原始返回可以下载并核对 SHA-256，保存 12 个月。手机 App 用真机提问，豆包、元宝、千问、DeepSeek、Kimi、文心 App 能附截图和平台官方分享链接（DeepSeek 截的是手机里打开的分享页，其余是 App 整屏），客户自己点开核对。2026 年 11 月 21 日至 12 月 21 日，33 个入口一共提交 17,500 条，采到 16,801 条（96%）；其中 ChatGPT 网页 2,175 条全部采到，百度 AI 搜索 552 条全部采到，DeepSeek 官方接口 885 条采到 876 条，豆包网页（未登录）394 条采到 392 条。[每个入口的条数](https://www.askcrawl.com/zh/research/capture-reliability/)都公开。

### 怎么收费

- **没采到不收费。** 有回答、没出现 AI 回答和拒绝回答的照常收费。没采到的条目仍在结果里，`failure_reason` 写明原因，不会悄悄少一条。
- **重跑不会重复扣费。** 同一个 `idempotency_key` 拿回同一个任务，提交后断线再跑也一样。想重新采，把 `run-1` 改成 `run-2`。
- **`max_price` 是整次的上限**，自动补采也算在内；可能超过就不提交。不想自动补采，传 `retry_failed=0`。
- `run.charged` 是实际花费。没有月费，从预付余额里扣，余额不过期。每种结果怎么收费见[价格页](https://www.askcrawl.com/zh/pricing/#outcomes)。

### 能做什么

| 方法 | 做什么 | 收费 |
|---|---|---|
| `quote(prompts, engines, samples)` | 先看最多花多少钱 | 免费 |
| `ask_many(prompts, engines, samples, max_price=…)` | 一次问多题，拿回全部回答 | 按条 |
| `ask(…)`, `wait(job_id)`, `answers(job_id)` | 同样的事分步做 | 按条 |
| `jobs()`, `job(id)`, `cancel(id)` | 任务列表、进度、取消 | 免费 |
| `quote_retry(job_id)`, `retry(job_id, quote_id)` | 只补没采到的 | 按条 |
| `judgments(…)`, `recommendations(…)` | 回答推荐了谁，附原句 | 免费 |
| `visibility(job_ids, brand=…)`, `compare(a, b)` | 提及率、引用率和 95% 区间 | 免费 |
| `check_citations(job_ids, urls)` | 哪些回答引用了你的文章，按网址或 `{"url": …, "title": …}` 找，公众号要给标题 | 免费 |
| `suggest_questions(brand, category)` | 客户可能怎么问 AI | 免费 |
| `quote_sites(…)`, `search_sites(…)`, `site_search(id)` | 一个词搜多个平台 | 按次 |
| `call(path, params)` | 其他数据接口：搜索结果页、网页正文 | 按次 |
| `create_monitor(…)`, `monitors()`, `monitor_runs(id)`, `run_monitor(id)` | 定期提问，自己设金额上限 | 按条 |
| `answer(id)`, `evidence(id)` | 单条回答；原始返回和校验值 | 免费 |
| `account()`, `catalog()` | 余额；平台和价格 | 免费 |
| `request(method, path)` | [OpenAPI](https://www.askcrawl.com/zh/openapi.json) 里的其他接口 |  |

[文档](https://www.askcrawl.com/zh/docs/) · [接口参考](https://www.askcrawl.com/zh/docs/api/) · [价格](https://www.askcrawl.com/zh/pricing/) · [给 AI 助手用（MCP）](https://www.askcrawl.com/zh/docs/mcp/) · [抽样要多少次](https://www.askcrawl.com/zh/docs/sampling/)

MIT licensed. Use of the service is governed by the [AskCrawl terms](https://www.askcrawl.com/terms/). Operated by Aurevant LLC. Not affiliated with the AI platforms named here.
