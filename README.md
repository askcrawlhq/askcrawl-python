AskCrawl — China & Global Consumer AI Answers & GEO Visibility Data API (Doubao, DeepSeek, Tencent Yuanbao, Qwen, RedNote Diandian, ChatGPT, Perplexity, Gemini, Google AI Overviews & AI Mode). Real web & mobile app responses with three-state citations (used/listed/unknown).

AI 可见度 / GEO 监测数据接口，按条付费。取豆包、DeepSeek、元宝、千问手机 App 与网页真实回答，按端可带引用来源、检索词、商品卡、截图与官方分享链。

App | Basic USD | 100 prompts / 100 题
---|---|---
Doubao / Yuanbao / Qwen 各|`$0.0191`|`$1.91`
DeepSeek|`$0.0221`|`$2.21`
Image or thinking / 截图或思考各加至多（按端）|`$0.0191`|`$1.91`

托管 API 采集失败（failed）免费，拒答（refused）和无回答（no_answer）按条收费。试用同时未结最多 100 条。千问 App 查资料可列来源和 `cited`，购物可带淘宝商品卡。

`pip install askcrawl`。演示 Key 免费免注册，`DEMO_KEY` 只回固定样例。自己的题如“降噪耳机哪款值得买？”用 `["doubao.app", "deepseek.app", "yuanbao.app"]`，`max_price="0.0603"`。

`cited` 为 `true` 明引、`false` 只列、`null` 或缺失未知。元宝说“通勤降噪首选”，这是推荐。只看顺序无法判断。`judgments` 中 `judgment.recommendation` 为 `recommended` 推荐、`mentioned` 提及、`not_recommended` 劝退。

Available by surface: search fan-out queries, e-commerce product cards, full-page screenshots, HTML archives & SHA-256 checksums. Pay-per-answer, no monthly subscription, credits never expire.

**AskCrawl 实测 30 题，豆包 App 列出的网址仅 0.5% 也见于方舟联网接口。** In [AskCrawl’s Dec 23, 2026 comparison](https://www.askcrawl.com/research/doubao-app-vs-ark-api/?ref=askcrawl-python&utm_source=askcrawl-python), 0.5% is the mean share of app URLs found in Ark web search across the 29 prompts with app URLs. Using the union of both lists instead, overlap was 0.4% for Ark web search, 15% for the Doubao assistant API and 20% for two runs of the app. Keep each surface separate when measuring AI visibility.

## HTTP first · no dependencies

Run this with Python 3.9+. The free demo always returns saved answers. For live collection replace `key` with `os.environ["ASKCRAWL_API_KEY"]` after importing `os`. A live submission can spend up to `$0.0191`. HTTP uses the **X-Max-Price** header for the SDK’s `max_price` (Node `maxPrice`), never a JSON field. Reuse Idempotency-Key only for retries.

```py
import json, time, urllib.request as http

base = "https://api.askcrawl.com/v1"
key = "ac_DEMO-public-samples-no-charge"
max_price = "0.0191"
payload = {"prompts": ["500元以内的降噪耳机哪款值得买？"], "engines": ["yuanbao.app"], "samples": 1}

def call(path, body=None):
    headers = {"Authorization": "Bearer " + key}
    if body is not None:
        headers["Content-Type"] = "application/json"
        headers["Idempotency-Key"] = "askcrawl-python-yuanbao-run-1"
        headers["X-Max-Price"] = max_price
    req = http.Request(base + path, body, headers)
    with http.urlopen(req, timeout=30) as response:
        return json.load(response)["data"]

job = call("/answers", json.dumps(payload).encode())["item"]
print(job["id"])
while job["counts"]["pending"]:
    time.sleep(job.get("retry_after_seconds") or 15)
    job = call("/jobs/" + job["id"])["item"]
for answer in call("/answers?limit=100&job_id=" + job["id"])["items"]:
    if answer["engine"] == "yuanbao.app":
        print(answer["status"], answer["text"], answer["citations"])
```

Install the SDK for batch jobs and exports.

```bash
pip install askcrawl
```

## Batch a CSV · 批量采集

Set `ASKCRAWL_API_KEY`. Put one question per row in the `prompt` column of `questions.csv`. Line 1 quotes. Line 2 starts or resumes 100 prompts × two apps for up to `$4.12`. Use its output folder on line 3 to check progress.

```bash
askcrawl batch questions.csv --engines doubao.app,deepseek.app
askcrawl batch questions.csv --engines doubao.app,deepseek.app --max-spend 4.12
askcrawl batch RESULTS_FOLDER
```

`askcrawl again RESULTS_FOLDER` can spend the limit again. `askcrawl sources RESULTS_FOLDER` quotes linked posts before you approve a budget.

## Cost per answer and per 100 questions

USD, one basic answer per prompt. The trial allows up to 100 outstanding answers. Each is capped at `$0.03` including add-ons. Top up for the batch above. Images cost extra only if captured.

<!-- sdk-prices:start -->
| Surface | Engine | Basic | 100 questions | 100 with images, maximum | Available data |
|---|---|---:|---:|---:|---|
| Doubao App | `doubao.app` | `$0.0191` | `$1.91` | `$3.82` | sources with citation flags, searches, product cards, screenshot add-on, `$0.0191` extra only if captured |
| Tencent Yuanbao App | `yuanbao.app` | `$0.0191` | `$1.91` | `$3.82` | sources with citation flags, product cards, optional official share image and link, `$0.0191` extra only if captured |
| Qwen App | `qwen.app` | `$0.0191` | `$1.91` | `$3.82` | sources with citation flags, product cards, screenshot add-on, `$0.0191` extra only if captured |
| DeepSeek App | `deepseek.app` | `$0.0221` | `$2.21` | `$4.12` | sources with citation flags, searches (with thinking mode, `$0.0191` extra), optional screenshot of the official share page and its link, `$0.0191` extra only if captured |
| Xiaohongshu Diandian App | `xiaohongshu.diandian_app` | `$0.2113` | `$21.13` | `$23.04` | sources with citation flags, screenshot add-on, `$0.0191` extra only if captured |
| Doubao Web (signed out) | `doubao.web_signed_out` | `$0.00625` | `$0.625` | — | sources, searches |
| ChatGPT | `chatgpt.web` | `$0.0018` | `$0.18` | Full tier required | sources with citation flags, searches, product cards, screenshot add-on (full tier), `$0.0005` extra only if captured |
| Google AI Overviews | `google.ai_overview` | `$0.0016` | `$0.16` | — | sources (citation flags on full tier) |
<!-- sdk-prices:end -->

DeepSeek App with thinking and a screenshot costs up to `$0.0603` each, `$6.03` for 100. Quote free via `POST /v1/answers/quote`. Check `data.item.max_charge` against your budget. No-answer and refused results are charged. Failed captures are free and include `failure_reason`.

**豆包 App 截图多少钱？** 截到才加 `$0.0191`，基础版只加截图时最高 `$0.0382`，需先充值。没出现 AI 回答和拒绝回答的照常收费。每单 1～100 题，题数 × 端数 × 次数 ≤ 500。

Reverse lookup (`/v1/questions/mentions/list`) costs `$0.30` per successful call for up to 100 results. Empty and partial pages cost the same. Top up first.

反查引用每次成功调用 `$0.30`，最多返回 100 条。空结果、不足一页都按一次收费，每翻一页另计一次。请求失败不收费。

## cURL · same demo, no SDK

Bash and Python 3. For a new live job, change both the key and request ID.

```bash
set -eu
api=https://api.askcrawl.com/v1
auth='Authorization: Bearer ac_DEMO-public-samples-no-charge'
max_price=0.0191
job=$(curl -fsS "$api/answers" -H "$auth" -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: askcrawl-python-curl-run-1' -H "X-Max-Price: $max_price" \
  -d '{"prompts":["500元以内的降噪耳机哪款值得买？"],"engines":["yuanbao.app"],"samples":1}')
id=$(printf '%s' "$job" | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["item"]["id"])')
echo "$id"
```

In the same shell, poll the job and fetch the results.

```bash
while true; do
  job=$(curl -fsS "$api/jobs/$id" -H "$auth")
  pending=$(printf '%s' "$job" | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["item"]["counts"]["pending"])')
  [ "$pending" = 0 ] && break
  sleep 15
done
curl -fsS "$api/answers?limit=100&job_id=$id" -H "$auth"
```

## Read saved answers first

```python
from askcrawl import AskCrawl, DEMO_KEY
run = AskCrawl(api_key=DEMO_KEY).ask_many("500元以内的降噪耳机哪款值得买？",
    ["doubao.app", "deepseek.app", "yuanbao.app"],
    max_price="0.0603", idempotency_key="demo-1")
for a in run:
    print(a["engine"], a["prompt"], a["status"], (a.get("text") or "")[:150], (a.get("citations") or [])[:2])
```

These three saved prompts differ. Check `prompt` before comparing. 换自己的题，三个 App 均用基础版、各问一次、不选附加项，最高 `$0.0603`。

```python
from askcrawl import AskCrawl, DEMO_KEY

client = AskCrawl(api_key=DEMO_KEY)  # Free saved samples. Your own key collects live answers.
run = client.ask_many("Which running shoes are best for flat feet?", "chatgpt.web",
                      max_price="0.05", idempotency_key="python-demo-shoes-run-1")
answer = next(each for each in run if each["engine"] == "chatgpt.web")
print(answer["text"].split("\n\n")[1][:79])
print([source["url"] for source in answer["citations"] if source["cited"]][:2])
print(answer["search_queries"])
```

```text
My top recommendation is the **Brooks Adrenaline GTS 25** for everyday running.
['https://www.runnersworld.com/gear/a25750345/running-shoes-flat-feet/', 'https://runrepeat.com/guides/best-flat-feet-running-shoes']
['best running shoes for flat feet stability shoes guide 2026']
```

## Ask live questions and export CSV

Use a [personal API key](https://www.askcrawl.com/console/keys/?ref=askcrawl-python&utm_source=askcrawl-python) in `ASKCRAWL_API_KEY`. This paid example writes 12 rows. If interrupted, retry with the original key and unchanged inputs. For larger jobs follow `page.next_cursor` until empty when reading results over HTTP.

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

Continue with the same `run`. To count literal mentions without a model judgment, set `judge=False` in the judgments call. Read the quoted sentence before treating a mention as a recommendation.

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

## Verify screenshots, links and raw files

Call `GET /v1/answers/{id}/evidence` for an answer you own. Compare the **SHA-256 of the downloaded raw response** (`raw_url`) with `sha256`. This checks file integrity only. Save `share_url` separately. Refresh expired download links through the same endpoint. HTML archives last 90 days on supported surfaces. Check `page_archive` before requesting `archive: true`. Screenshots last 12 months.

Check the platform image. In the Doubao, Yuanbao, Qwen, DeepSeek, Kimi and ERNIE apps it shows the evidence available with `screenshot: true`. For Yuanbao, expect an official share image, for DeepSeek, the answer's share page opened on the phone.

Qwen App answers may list sources and Taobao product cards. A single answer can contain both. 分别看 `citations` 和 `products`，一条回答可能同时有来源和商品卡。千问网页列出的链接若为 `cited: null`，还不知道正文是否采用。

| 平台 | 入口 | 编号 | 可返回 |
|---|---|---|---|
| 千问 App | 手机 App | `qwen.app` | 来源和引用标记、商品卡 |

手机 App 用真机提问，豆包、元宝、千问、DeepSeek、Kimi、文心 App 能附图片和官方分享链接。元宝返回官方分享长图，DeepSeek 截的是手机里打开的分享页。豆包和千问可看 App 整屏。

## Weekly monitoring and webhooks

Optional paid schedule, billed separately. This creates a weekly monitor with its own monthly spending limit.

```python
monitor = client.create_monitor({
    "name": "crm weekly", "prompts": ["best crm for small business"], "engines": ["chatgpt.web"], "samples": 3,
    "brands": [{"brand": "HubSpot", "domains": ["hubspot.com"]}], "frequency": "weekly", "weekday": 1, "hour": 8,
    "max_charge_per_month": "2",
})
print(monitor["id"], monitor["next_run_at"])
```

Verify notifications using the original request bytes. Deduplicate events by ID.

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

## 中文示例

免费读取 DeepSeek App 固定样例，筛选明确引用的来源。

```python
from askcrawl import AskCrawl, DEMO_KEY

client = AskCrawl(api_key=DEMO_KEY)  # 演示 Key：不用注册，返回存好的真实回答
run = client.ask_many("敏感肌用什么防晒霜比较好？", "deepseek.app", max_price="0.05", idempotency_key="python-demo-zh-1")
answer = next(each for each in run if each["engine"] == "deepseek.app")
print(answer["text"])                                         # 回答原文
print([s["url"] for s in answer["citations"] if s["cited"]])  # 正文明确引用的网页
```

下面用自己的 Key 实采两道题，导出 CSV。断线后沿用原编号。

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

<!-- cost-zh:start -->
- **一个 AskCrawl Key，一种返回格式。** 还可问百度 AI 搜索、夸克搜索、抖音 AI 搜、小红书点点（App）、微信搜一搜 AI、知乎直答。
- **AskCrawl 按条付费，没有月费，没采到不收费。** 豆包网页每条约 ¥0.042 起，豆包 App、元宝 App、千问 App 约 ¥0.128，DeepSeek App 约 ¥0.148，ChatGPT 网页约 ¥0.012。新账户送 `$0.20`，约够 10 条豆包 App。提交前免费报价，可能超过你设的上限就不提交。
- **付费分单（需充值）。** 20 个客户、每家 10 个问题，在豆包网页（未登录）、千问网页、百度 AI 搜索、DeepSeek 官方接口、元宝网页、Kimi 网页各问一次。每户一单 60 条，`$0.6335`。20 单共 1,200 条，约 `$12.67`（约 ¥85）。逐户报价，核对总预算并确认后分单提交，结果可合成一张表。每单最多 100 题、500 条回答。
<!-- cost-zh:end -->

<!-- trial-zh:start -->
新账户送 `$0.20` 试用额度，用在单条（含截图、深度思考这些附加项）不超过 `$0.03` 的采集上，分批约够 111 条 ChatGPT 网页回答，或 10 条豆包 App。
<!-- trial-zh:end -->

## Capture history

- **Volume.** From November 21 to December 21, 2026, AskCrawl was sent 17,500 questions on 33 platforms and collected 16,801 answers, 96%. That includes 2,175 of 2,175 ChatGPT answers, 1,515 of 1,516 Google AI Overviews, 1,692 of 1,702 Gemini answers and 1,733 of 1,753 Google AI Mode answers. [Current capture rates](https://www.askcrawl.com/status/?ref=askcrawl-python&utm_source=askcrawl-python) are public.

2026 年 11 月 21 日至 12 月 21 日，33 个入口一共提交 17,500 条，采到 16,801 条（96%）；其中 ChatGPT 网页 2,175 条采到 2,175 条，百度 AI 搜索 552 条采到 552 条，DeepSeek 官方接口 885 条采到 876 条，豆包网页（未登录）394 条采到 392 条。[近期各入口采集情况](https://www.askcrawl.com/zh/status/?ref=askcrawl-python&utm_source=askcrawl-python)都公开。

[PyPI](https://pypi.org/project/askcrawl/) · [npm](https://www.npmjs.com/package/askcrawl) · [API docs](https://www.askcrawl.com/docs/?ref=askcrawl-python&utm_source=askcrawl-python) · [Prices](https://www.askcrawl.com/pricing/?ref=askcrawl-python&utm_source=askcrawl-python) · [Evidence](https://www.askcrawl.com/docs/evidence/?ref=askcrawl-python&utm_source=askcrawl-python) · [中文文档](https://www.askcrawl.com/zh/docs/?ref=askcrawl-python&utm_source=askcrawl-python) · [MCP](https://github.com/askcrawlhq/askcrawl-mcp)

MIT SDK · AskCrawl support at support@askcrawl.com. AskCrawl is operated by Aurevant LLC and is independent of the AI platforms.
