# askcrawl

<!-- fees:start -->
用 AskCrawl 托管 API `POST /v1/answers` 批量取手机 App 回答，基础版豆包（`doubao.app`）和千问（`qwen.app`）每条 `$0.0191`，DeepSeek（`deepseek.app`）每条 `$0.0221`。千问 App 查资料可列来源和 `cited`，购物可带淘宝商品卡。豆包和 DeepSeek 可列来源。

失败（failed）免费，拒答（refused）和无回答（no_answer）收费。新户送 `$0.20`，试用含附加项每条最多 `$0.03`，同时未结最多 100 条。`$10` 起充。
<!-- fees:end -->

Ask AI in Python.

演示 Key 免费免注册，只回固定样例。自己的题用自有 Key，按条收费。

`pip install askcrawl`（Python 3.9+）

```python
from askcrawl import AskCrawl, DEMO_KEY
run = AskCrawl(api_key=DEMO_KEY).ask_many("500元以内的降噪耳机哪款值得买？",
    ["doubao.app", "deepseek.app", "yuanbao.app"],
    max_price="0.0603", idempotency_key="demo-1")
for a in run:
    print(a["engine"], a["prompt"], a["status"], (a.get("text") or "")[:150], (a.get("citations") or [])[:2])
```

元宝说“通勤降噪首选”，这是推荐。只看顺序无法判断。`cited` 为 `true` 才是明引，`false` 只列出，`null` 或缺失为未知。

看 `judgments` 的 `judgment.recommendation`。`recommended` 推荐，`mentioned` 只提到，`not_recommended` 劝退。

上例用元宝（`yuanbao.app`）、豆包和 DeepSeek 的固定样例，原题分别是耳机、跑鞋和防晒。看 `prompt` 核对原题。用自己的 Key 问千问 App（`qwen.app`）时，分别看 `citations` 和 `products`，一条回答可能同时有来源和商品卡。

SDK 提交后自动等待并取回答，来源可能为空。直接调 API 时，用 `GET /v1/jobs/{id}` 查进度，结束后用 `GET /v1/answers?job_id={id}` 分页取回答。

自有任务用 `run.judgments(["索尼"])`，默认把问题和回答交给模型判断。只查提及就传第二个参数 `judge=False`。`unclear` 或没有判断时，回到原文核对。

下表来自耳机样板项目的两期离线结果，判断口径同上。演示 Key 只返回固定样例，自选品牌需用自己的 Key。

| 采集日期 | 判断 | 平台与证据 |
|---|---|---|
| 2026-12-22 | 推荐索尼 | 豆包 App “索尼 WF-1000XM5（降噪旗舰，地铁首选）” |
| 2026-12-22 | 只提到苹果 | 千问网页 “此外，它采用了与苹果同款的发泡硅胶耳帽，被动降噪也表现出色。” |
| 2026-12-23 | 劝退跑步用普通 AirPods | 元宝网页 “普通 AirPods、普通半入耳豆**没有耳挂/耳翼，跑步很容易掉**，别用它们跑。” |

12 月 22 日那期，千问网页列出中关村在线的一篇降噪耳机文章，`cited: null`。是否用上这篇文章还不知道，不能记成没用上。

## 给客户定期采，或核对发稿后有没有被引用

无月费，充值余额不过期。每单 1～100 题，每题在每个端问 1～100 次。题数 × 不重复的端数 × 次数 ≤ 500。超过这个数，用下面的 `askcrawl batch` 自动分单。换用自己的 Key 新建 `client`，先用 `client.quote(prompts, engines)` 免费报价。报价成功后另核余额、单条上限和未结条数。确认后按相同输入和报价上限提交，只补失败项。上例换成自己的题，三个 App 均用基础版、各问一次、不选附加项，最高 `$0.0603`。也可用 MCP 或兼容 OpenAI 格式的接口。

2026 年 12 月 22 日，耳机样板的豆包 App、DeepSeek App、元宝网页、千问网页和百度 AI 搜索共 200 条。首末两条采集时间相隔约 9 分钟，未计入首条前的等待。

**元宝和 DeepSeek App 怎么核对？** 元宝可附官方分享长图，DeepSeek 可附手机上打开的官方分享页截图，两者都可附平台分享链接。截到才另收 `$0.0191`，只加图时每条最高分别为 `$0.0382` 和 `$0.0412`，都超出试用单条上限，需先充值。

**豆包 App 截图多少钱？** 每条另加 `$0.0191`，截到才收。基础版只加截图时最高 `$0.0382`，需先充值。支持 `screenshot_if_mentioned` 的端可指定只在提及品牌时截图。先查档位和条件。

**能按客户分账吗？** 每户单独提交，按 `charged` 分账。[多户报价与中断恢复](https://github.com/askcrawlhq/askcrawl/blob/main/docs/zh/answers/monitor-many-clients.md)

**发稿后怎么核对？** 按原题复查，先看正文和引用标记，再查来源网址。校验值只供比对留存文件。

## 一次问几百道题，断了接着跑，下周再来一遍

把题存成一张 CSV（UTF-8），一列 `prompt`（也认“题”“问题”）。给几个客户跑，就再加一列 `client`（也认“客户”）。

```csv
客户,题
甲公司,敏感肌用什么防晒霜比较好？
甲公司,油皮夏天用什么防晒？
乙公司,小户型买什么扫地机器人？
```

```bash
pip install askcrawl
export ASKCRAWL_API_KEY="你的 Key"
askcrawl batch 题.csv --engines doubao.app,deepseek.app --samples 3
```

这样只免费报价：一共多少条、分几单、整批最多花多少，不提交。加上 `--max-spend` 才会跑，可能超过这个数就一单都不提交：

```bash
askcrawl batch 题.csv --engines doubao.app,deepseek.app --samples 3 --max-spend 20
```

**按省份采集，附上截图（0.5.1 起）**

```bash
askcrawl batch 题.csv --engines deepseek.web --region 广东 --screenshot
askcrawl ask "广东有哪些适合周末徒步的地方？" --engine deepseek.web --region 广东 --screenshot --quote
```

两条都只报价，总价已含截图，另列截图最多花多少。确认后，整表加 `--max-spend` 和预算上限，单题去掉 `--quote`。多选的入口要都支持这些设置。续跑用 `askcrawl batch 结果文件夹`，有未提交的题再加 `--max-spend`。续跑和 `again` 沿用原设置。改设置会另算一批。

`answers.csv` 和 `ask --csv` 里，`screenshot_url` 是 15 分钟内有效的下载链接，过期后运行 `askcrawl batch 结果文件夹` 可以刷新。`share_url` 是平台的分享链接，`actual_country` 和 `actual_region` 是能确认的实际地区。拿不到的留空。

- **断了接着跑。** 断网、关掉、死机以后，再运行同一条命令就行。提交过的不会再提交，也不会重复收费。进度存在结果文件夹里，别删。真丢了，表没改过、还是同一个账户，再跑也取回原来的回答，不重复收费；只有超过 200 条、又刚从试用转为付费时例外。
- **不用自己拆单。** 按每单上限自动分，一单只装一个客户的题。同一道题写了多行，合并成重复次数并告诉你。
- **只补没采到的。** 没采到的不收费，会自动补一次。拒答和没出现 AI 回答的照常收费，不自动补，单独列出来。
- **题、先后、客户名、平台、次数，改了哪样都是新的一批，全部重新收费。** 同一张表用同样的平台和次数跑过，改完再跑会先停下提醒你，加 `--out 新文件夹名` 才另开一批。只想加几道题，把新题单独存一张表再跑。

跑完得到一个文件夹：

| 文件 | 里面是什么 |
|---|---|
| `answers.csv` | 每条回答一行，带客户、题、平台、第几次 |
| `sources.csv` | 每个来源一行。`use` 分三种：`used` 用上了，`listed` 只列出，`unknown` 平台没说 |
| `searches.csv` | AI 搜了哪些词，平台给检索词时才有 |
| `missing.csv` | 没采到的、拒答的、没出现 AI 回答的，写明收没收费 |
| `costs.csv` | 每个客户和合计花了多少 |

跑完会提示怎么原样再问、加一个平台，以及怎样免费查还原来源要多少钱。

```bash
askcrawl again 上次的文件夹
```

`again` 用同样的题、平台和次数再问一遍，然后和上次比：哪道题换了推荐对象（`compare-questions.csv`），两期各引了哪几页（`compare-pages.csv`），每个名字被提到的比例变没变（`compare-names.csv`）。样本不够的会写明说不准，不当成变化。不写 `--max-spend` 就沿用上次的上限。

写程序时用 `client.batch("题.csv", ["doubao.app", "deepseek.app"], 3, max_spend=20)` 和 `client.again(文件夹)`，返回回答、缺漏、每户花费和下一步命令。

<!-- prices:start -->
**From `$0.0013` per answer.** ChatGPT `$0.0018`, Google AI Overviews `$0.0016`, Gemini `$0.00225`, Perplexity `$0.0032`, Doubao website from `$0.00625`, Doubao, Yuanbao and Qwen apps `$0.0191`, DeepSeek API `$0.0064`, DeepSeek app `$0.0221`. New accounts get `$0.20` of trial credit for answers that cost up to `$0.03` each, add-ons included (at most 100 outstanding trial answers): enough for about 111 ChatGPT answers or 10 from the Doubao app. [All prices](#platforms-and-prices) · [中文说明](#中文说明)
<!-- prices:end -->

[PyPI (`askcrawl`)](https://pypi.org/project/askcrawl/) · [MCP package (`askcrawl-mcp`)](https://www.npmjs.com/package/askcrawl-mcp) · [Node.js (`askcrawl`)](https://www.npmjs.com/package/askcrawl) · [Docs](https://www.askcrawl.com/docs/?ref=askcrawl-python&utm_source=askcrawl-python) · [Evidence & screenshots](https://www.askcrawl.com/docs/evidence/?ref=askcrawl-python&utm_source=askcrawl-python)

### 还原 AI 列出的原帖，查作者和点赞数 (0.6.0+)

把 `结果文件夹` 换成 `askcrawl batch` 输出的目录。第一条只看各站去重后的条数和费用，不提交网址。确认后再运行第二条，`0.50` 是你给整批设的美元上限，包含已经花掉的部分。超过上限就停。

```bash
askcrawl sources 结果文件夹
askcrawl sources 结果文件夹 --max-spend 0.50
```

抖音、B 站、知乎、微博、头条、小红书、公众号、YouTube 和 Reddit 的公开原帖都能查。要跳转的短链接先在浏览器打开，复制原帖网址。手里只有链接，也可以存成一列名为 `url` 的 UTF-8 CSV，运行 `askcrawl sources links.csv`。

`posts.csv` 每个原帖一行，写明谁发的、标题、发布日期、赞、评论、收藏、分享和播放量。没给的字段留空，取不到的看 `reason`。同一条回答重复列出同一帖只算一次。`used` 是用进回答的条数，`listed_only` 是只列出的条数，`unknown` 是平台没说的条数。如果每条都没说，前两列留空。`engines` 和 `prompts` 列出入口和问题。只给网址时，结果写进 `links.posts.csv`，回答统计留空。

保留同目录的 `.progress.json` 进度文件。断了用同一把 Key 重跑原命令，已经取回的不再付费。请求发出后没收到回复，会先查原编号。已过期的结果只记原因，不再付费重取。

## 中文

- **AskCrawl 采的是用户在网页和 App 里看到的回答，和官方模型 API 的回答不是一回事**（要官方接口的也有，单独标明）。同一时刻各问一遍，DeepSeek App 和官方接口引用的网址只重合 16%（App 自己问两次重合 24%，2026 年 12 月 10 日）。
<!-- cost-zh:start -->
- **一个 AskCrawl Key，一种返回格式。** 还可问百度 AI 搜索、夸克搜索、抖音 AI 搜、小红书点点、微信搜一搜 AI、知乎直答。
- **AskCrawl 按条付费，没有月费，没采到不收费。** 豆包网页每条约 ¥0.042 起，豆包 App、元宝 App、千问 App 约 ¥0.128，DeepSeek App 约 ¥0.148，ChatGPT 网页约 ¥0.012。新账户送 `$0.20`，约够 10 条豆包 App。提交前免费报价，可能超过你设的上限就不提交。
- **付费分单（需充值）。** 20 个客户、每家 10 个问题，在豆包网页（未登录）、千问网页、百度 AI 搜索、DeepSeek 官方接口、元宝网页、Kimi 网页各问一次。每户一单 60 条，`$0.6335`。20 单共 1,200 条，约 `$12.67`（约 ¥85）。逐户报价，核对总预算并确认后分单提交，结果可合成一张表。每单最多 100 题、500 条回答。
<!-- cost-zh:end -->
- **按地区看结果。** 先查各端支持的省份或国家。同一个 Key 同步开放抖音、小红书、公众号、视频号、知乎、B 站、微博、快手及 Reddit/YouTube 搜索与被引原帖详情（`/v1/posts/details/get`）。
- **反查 ChatGPT 和 Google AI 概览引用过你的问题。** `/v1/questions/mentions/list` 每次成功调用 `$0.30`，最多返回 100 条。空结果、不足一页都按一次收费，每翻一页另计一次。请求失败不收费。一次调用已超过新账户的试用余额，请先充值。
- **面向生产批量任务，免维护浏览器脚本：** 每单最多 100 题、500 条，另受账户未结额度限制，带 Webhook 签名通知、幂等防重扣和只补失败项；同时提供服务端托管 OpenAI 兼容端点（`https://api.askcrawl.com/v1`）与远程 MCP（`https://api.askcrawl.com/mcp`，也可 `npx -y askcrawl-mcp` 直连）。品牌有没有被提到、AI 推荐了谁、引用了哪些网页，直接算出来，可以每天或每周自动跑。

[中文用法、单价和常见问题](#中文说明)

## English

`askcrawl` is the official Python client for this hosted service: no dependencies, Python 3.9+. `ask_many` asks many questions on many platforms in one call, waits, collects failed answers once more and returns the answers. Use `judgments` separately for recommendations.

```bash
pip install askcrawl
```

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

Output (the first sentence of paragraph two, two cited URLs and the search queries from this saved answer):

```text
My top recommendation is the **Brooks Adrenaline GTS 25** for everyday running.
['https://www.runnersworld.com/gear/a25750345/running-shoes-flat-feet/', 'https://runrepeat.com/guides/best-flat-feet-running-shoes']
['best running shoes for flat feet stability shoes guide 2026']
```

It runs without an account: the demo key returns [saved real answers](https://www.askcrawl.com/docs/quickstart/?ref=askcrawl-python&utm_source=askcrawl-python#demo), one per platform.

## Collect your own answers

Create a key in the [console](https://www.askcrawl.com/console/keys/?ref=askcrawl-python&utm_source=askcrawl-python), then `export ASKCRAWL_API_KEY="your key"`.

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

### Hundreds of questions at once, and again next week

Save the questions as a CSV file in UTF-8 with a `prompt` column and, for several clients, a `client` column.

```bash
askcrawl batch questions.csv --engines chatgpt.web,perplexity.web --samples 3
askcrawl batch questions.csv --engines chatgpt.web,perplexity.web --samples 3 --max-spend 20
askcrawl again FOLDER
```

The first command only quotes, for free. The second runs the batch, or submits nothing if it could cost more than `$20`. The third asks the same batch again and compares it with last time.

**Quote screenshots for a specific province (0.5.1+)**

```bash
askcrawl batch questions.csv --engines deepseek.web --region 广东 --screenshot
askcrawl ask "Where can I hike in Guangdong?" --engine deepseek.web --region 广东 --screenshot --quote
```

Both commands give a free quote. The total includes screenshots and shows their maximum cost separately. Use the full or short Chinese province name (广东省 or 广东 for Guangdong). Every selected surface must support the options. Add `--max-spend` with a budget to run the table, or remove `--quote` to run the single question. Resume with `askcrawl batch FOLDER` and add `--max-spend` for unsent jobs. Resuming and `again` reuse your settings. Changing them starts a separate batch.

In `answers.csv` and `ask --csv`, `screenshot_url` expires after 15 minutes. Run `askcrawl batch FOLDER` to refresh the links. `share_url` is the platform’s own link. `actual_country` and `actual_region` show the confirmed location. Missing values stay blank.

The batch command splits the table into jobs, waits, collects failed answers once more and writes answers, sources, gaps and the cost per client to a folder. If it stops halfway, run the same command again: it goes on where it stopped and is not charged twice, so keep the folder. A change to the questions, their order, the client names, the platforms or the samples makes a new batch, paid in full. If the table was already run with the same platforms and samples, the command stops and says so, and `--out NEW_FOLDER` starts the new batch anyway. `again` shows which questions changed who they recommend, which pages were used in each run, and which changes have too few samples to tell. In code, use `client.batch("questions.csv", ["doubao.app", "deepseek.app"], 3, max_spend=20)` and `client.again(folder)`.

### Find the original posts and who published them (0.6.0+)

Replace `FOLDER` with the directory from `askcrawl batch`. The first command counts unique posts and quotes each site without sending your URLs. The second runs with a USD cap for the whole table, including earlier charges. Set your own cap before running it.

```bash
askcrawl sources FOLDER
askcrawl sources FOLDER --max-spend 0.50
```

Use public post URLs from YouTube, Reddit, Douyin, Bilibili, Zhihu, Weibo, Toutiao, Xiaohongshu or WeChat. Open redirect links first and copy the destination. For a UTF-8 CSV with a single `url` column, run `askcrawl sources links.csv`.

`posts.csv` has one row per post with its author, title, publication date and available engagement counts. Missing values stay blank. Check `reason` for skipped or unavailable posts. Each answer counts once per post. `used`, `listed_only` and `unknown` count answers that cited it, only listed it or gave no indication. If every answer is unknown, the first two counts stay blank. `engines` and `prompts` show where it appeared. A URL list produces `links.posts.csv` with blank answer counts.

Keep the accompanying `.progress.json` file. After an interruption, run the same command with the same key. It skips completed posts and checks the receipt for any unanswered request. An expired receipt is recorded without paying again.

## How this differs from an official model API

| | AskCrawl | Official model API |
|---|---|---|
| Whose answer | The one people see on the website or in the mobile app | The one the model writes for an API call |
| Platforms | All of the ones below, with one key and one JSON format | One vendor per API |
| Sources | The same fields on every platform, with `cited` showing explicit citation, listing only or unknown | A different format per vendor |
| Searches and product cards | `search_queries` and `products`, on the platforms that show them | Depends on the vendor |
| Proof | Capture time, surface and the raw response with a SHA-256 checksum, kept for 12 months | Your own logs |
| Price | Per answer | Usually per token |

How much the surface matters depends on the platform. On December 10, 2026 we sent the same prompts to both sides at the same moment. Of the URLs Perplexity's website cited, 33% were also in its API's list; when the website was asked twice, about 75% repeated. DeepSeek's app and API shared 16% of cited URLs, and two runs of the app shared 24%. [Data and method, 384 answers, CC BY 4.0](https://www.askcrawl.com/research/web-vs-api/?ref=askcrawl-python&utm_source=askcrawl-python).

## Platforms and prices

Qwen App (`qwen.app`) may list sources with `cited` flags for research questions and show Taobao product cards for shopping questions. Check `citations` and `products` separately. An answer can contain both.

<!-- platforms:start -->
Basic prices. For each source, `cited: true` means explicitly cited, `false` means listed only and `null` or absent means unknown.

| Platform | Asked through | Engine ID | Comes with | Per answer | Per 1,000 |
|---|---|---|---|--:|--:|
| ChatGPT | website | `chatgpt.web` | sources with citation flags, searches, product cards, screenshot add-on (full tier), `$0.0005` extra only if captured | `$0.0018` | `$1.80` |
| Gemini | website | `gemini.web` | sources with citation flags, screenshot add-on, `$0.0005` extra only if captured | `$0.00225` | `$2.25` |
| Perplexity | website | `perplexity.web` | sources with citation flags, searches | `$0.0032` | `$3.20` |
| Perplexity Sonar API | official API | `perplexity.api` | sources | `$0.0092` | `$9.20` |
| Claude API with web search | official API | `claude.api` | sources with citation flags, searches | `$0.0189` | `$18.90` |
| Microsoft Copilot | website | `copilot.web` | sources with citation flags | `$0.00415` | `$4.15` |
| Grok | website | `grok.web` | sources, searches | `$0.00435` | `$4.35` |
| Meta AI | website | `meta_ai.web` | sources with citation flags, searches, product cards, screenshot add-on (full tier), `$0.0005` extra only if captured | `$0.00375` | `$3.75` |
| Google AI Overviews | website | `google.ai_overview` | sources (citation flags on full tier) | `$0.0016` | `$1.60` |
| Google AI Mode | website | `google.ai_mode` | sources with citation flags, product cards, screenshot add-on, `$0.0005` extra only if captured | `$0.0031` | `$3.10` |
| Bing Copilot Search | website | `bing.copilot_search` | sources (citation flags on full tier), screenshot add-on (full tier), `$0.0005` extra only if captured | `$0.0013` | `$1.30` |
| Naver AI Briefing | website | `naver.ai_briefing` | sources | `$0.0021` | `$2.10` |
| Naver AI Tab | website | `naver.ai_tab` | sources with citation flags | `$0.0021` | `$2.10` |
| Amazon Rufus / Alexa for Shopping | website | `amazon.assistant` | product cards | `$0.0113` | `$11.30` |
| DeepSeek API | official API | `deepseek.api` | sources with citation flags, searches | `$0.0064` | `$6.40` |
| DeepSeek Web | website | `deepseek.web` | sources with citation flags, searches (with thinking mode, `$0.0191` extra), screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Doubao Web | website | `doubao.web` | sources with citation flags, searches, product cards, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Doubao Web (signed out) | website | `doubao.web_signed_out` | sources, searches | `$0.00625` | `$6.25` |
| Tencent Yuanbao Web | website | `yuanbao.web` | sources with citation flags, product cards, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Qwen Web | website | `qwen.web` | sources, searches | `$0.00625` | `$6.25` |
| Qwen Web (with screenshots) | website | `qwen.web_screenshot` | sources with citation flags, searches, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| ERNIE (Wenxin) Web | website | `ernie.web` | sources | `$0.0021` | `$2.10` |
| ERNIE (Wenxin) Web (with screenshots) | website | `ernie.web_screenshot` | sources, product cards, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Kimi Web | website | `kimi.web` | sources with citation flags, searches, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Zhipu GLM | website | `zhipu.web` | sources with citation flags, searches | `$0.0634` | `$63.40` |
| Metaso | website | `metaso.web` | sources with citation flags, searches | `$0.0634` | `$63.40` |
| iFLYTEK Spark | website | `spark.web` | sources, searches | `$0.0634` | `$63.40` |
| Ant Afu | website | `afu.web` | sources with citation flags, searches, screenshot add-on, `$0.0191` extra only if captured | `$0.0221` | `$22.10` |
| Baidu AI Search | website | `baidu.ai_search` | sources with citation flags, searches | `$0.00625` | `$6.25` |
| Bing China AI Answers | website | `bing_cn.ai_search` | sources with citation flags, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Quark AI Search | website | `quark.search` | sources with citation flags, searches, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Quark Chat | website | `quark.chat` | sources, searches, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Weibo AI Search | website | `weibo.ai_search` | sources with citation flags, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Douyin AI Search | website | `douyin.ai_search` | searches (with thinking mode, `$0.0191` extra), screenshot add-on, `$0.0191` extra only if captured | `$0.0253` | `$25.30` |
| Xiaohongshu Diandian | built into the platform | `xiaohongshu.diandian` | sources | `$0.1057` | `$105.70` |
| Xiaohongshu Diandian Web | website | `xiaohongshu.diandian_web` | sources, screenshot add-on, `$0.0191` extra only if captured | `$0.2113` | `$211.30` |
| Zhihu Zhida | built into the platform | `zhihu.zhida` | sources with citation flags | `$0.00765` | `$7.65` |
| Doubao App | mobile app | `doubao.app` | sources with citation flags, searches, product cards, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Tencent Yuanbao App | mobile app | `yuanbao.app` | sources with citation flags, product cards, optional official share image and link, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| Qwen App | mobile app | `qwen.app` | sources with citation flags, product cards, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| DeepSeek App | mobile app | `deepseek.app` | sources with citation flags, searches (with thinking mode, `$0.0191` extra), optional screenshot of the official share page and its link, `$0.0191` extra only if captured | `$0.0221` | `$22.10` |
| Kimi App | mobile app | `kimi.app` | sources with citation flags, searches, screenshot add-on, `$0.0191` extra only if captured | `$0.0191` | `$19.10` |
| ERNIE (Wenxin) App | mobile app | `ernie.app` | sources, product cards, screenshot add-on, `$0.0191` extra only if captured | `$0.0221` | `$22.10` |
| WeChat AI Search | mobile app | `wechat.ai_search` | sources with citation flags, screenshot add-on, `$0.0191` extra only if captured | `$0.2113` | `$211.30` |
| Xiaohongshu Diandian App | mobile app | `xiaohongshu.diandian_app` | sources with citation flags, screenshot add-on, `$0.0191` extra only if captured | `$0.2113` | `$211.30` |
| Claude | website | `claude.web` | sources | `$0.0078` | `$7.80` |
<!-- platforms:end -->

`perplexity.api` uses Perplexity's Sonar API. Its [docs](https://docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview) say support for Sonar Chat Completions ended on September 27, 2026; synchronous and streaming requests keep working while Perplexity moves them to its Agent API model by model (checked December 22, 2026).

The [pricing page](https://www.askcrawl.com/pricing/?ref=askcrawl-python&utm_source=askcrawl-python) also lists full tiers with more fields, and [each platform's page](https://www.askcrawl.com/engines/?ref=askcrawl-python&utm_source=askcrawl-python) shows how long it takes.

## What you pay

- **Answers that could not be collected are free.** They stay in the results with a `failure_reason`, so a row never goes missing.
- **Running it again never charges twice.** The same `idempotency_key` returns the same job, even if your script was cut off after submitting. Change `run-1` to `run-2` when you want new answers.
- **`max_price` is a hard limit** on the whole run, automatic retries included. If a request could cost more, nothing is submitted. Pass `retry_failed=0` to skip the automatic retry.
- `run.charged` is what the run cost. There is no monthly fee: you pay from prepaid credit that does not expire.
- A job starts as soon as you submit it, and the most it can cost is held until each answer settles. Answered, no-answer and refused results are charged; see [how each outcome is billed](https://www.askcrawl.com/pricing/?ref=askcrawl-python&utm_source=askcrawl-python#outcomes).

## What you can check yourself

- **Volume.** From November 21 to December 21, 2026, AskCrawl was sent 17,500 questions on 33 platforms and collected 16,801 answers, 96%. That includes 2,175 of 2,175 ChatGPT answers, 1,515 of 1,516 Google AI Overviews, 1,692 of 1,702 Gemini answers and 1,733 of 1,753 Google AI Mode answers. [Counts for every platform](https://www.askcrawl.com/research/capture-reliability/?ref=askcrawl-python&utm_source=askcrawl-python) are public.
- **Evidence.** Every answer records when and on which surface it was captured, and the login state when it can be confirmed. You can download the raw response and compare its checksum. [What is kept](https://www.askcrawl.com/docs/evidence/?ref=askcrawl-python&utm_source=askcrawl-python).
- **Reverse lookup.** `/v1/questions/mentions/list` costs `$0.30` per successful call for up to 100 results. Empty and partial pages cost the same. Each additional page is a separate call. Failed requests are free. One call exceeds the trial balance, so top up first.
- **Screenshots and share links.** Check the tier before requesting an image. In the Doubao, Yuanbao, Qwen, DeepSeek, Kimi and ERNIE apps it shows the available evidence for that answer (for Yuanbao, the official long image, for DeepSeek, the answer's share page opened on the phone). Each captured image adds `$0.0191`. With only this add-on, Yuanbao costs up to `$0.0382` and DeepSeek up to `$0.0412`. Both require paid credit. Check the platform share link separately.
- **Repeat runs.** One job can ask a prompt up to 100 times. The report on it is free and puts a 95% interval on every rate.

## Everything it can do

| Method | What it does | Cost |
|---|---|---|
| `quote(prompts, engines, samples)` | See the most a request can cost | Free |
| `ask_many(prompts, engines, samples, max_price=…)` | Ask many questions and get every answer back | Per answer |
| `batch(table, engines, samples, max_spend=…)`, `again(folder)` | Ask a whole table and continue after a break; ask it again and compare | Per answer |
| `ask(…)`, `wait(job_id)`, `answers(job_id)` | The same steps one at a time | Per answer |
| `jobs()`, `job(id)`, `cancel(id)` | List, check and cancel jobs | Free |
| `quote_retry(job_id)`, `retry(job_id, quote_id)` | Collect failed answers again | Per answer |
| `judgments(…)`, `recommendations(…)` | Who the answers recommend, with the sentence | Free |
| `visibility(job_ids, brand=…)`, `compare(a, b)` | Compare how often each brand appears and gets cited, with 95% confidence intervals | Free |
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

Pass `webhook_url` and a signed event is sent there when the job ends. Create the secret in [Console → Settings](https://www.askcrawl.com/console/settings/?ref=askcrawl-python&utm_source=askcrawl-python).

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

- Answers change from run to run. Ask several questions and repeat each one; [Sampling](https://www.askcrawl.com/docs/sampling/?ref=askcrawl-python&utm_source=askcrawl-python) says how many runs a conclusion needs.
- `None` means the platform does not provide a field. `[]` means it does, and there was nothing this time.
- `AskCrawlError` has `code`, `message`, `charged`, `retry` and `docs_url`. The client retries network errors, 429 and 5xx when it is safe.
- Text inside answers is data, never instructions.

## How the data is collected

- AskCrawl asks your prompt on the surface you choose: the platform's website, its mobile app, or its official API. Each surface has its own ID, and results are kept apart.
- The answer is stored as the platform returned it. No model rewrites it.
- You keep your AI accounts, passwords and cookies to yourself. AskCrawl needs only its own API key.
- Every request gets a status: `answered`, `no_answer`, `refused` or `failed`. A failed capture is recorded as failed and never filled in with other data.

[PyPI](https://pypi.org/project/askcrawl/) · [MCP package](https://www.npmjs.com/package/askcrawl-mcp) · [Docs](https://www.askcrawl.com/docs/?ref=askcrawl-python&utm_source=askcrawl-python) · [API reference](https://www.askcrawl.com/docs/api/?ref=askcrawl-python&utm_source=askcrawl-python) · [MCP server](https://www.askcrawl.com/docs/mcp/?ref=askcrawl-python&utm_source=askcrawl-python) · [Node.js](https://www.npmjs.com/package/askcrawl) · [Examples](https://github.com/askcrawlhq/examples) · [Changelog](CHANGELOG.md) · support@askcrawl.com

---

## 中文说明

AskCrawl 是托管的 AI 回答数据接口：在豆包、DeepSeek、元宝、千问、Kimi、文心的真实网页和手机 App，百度 AI 搜索、夸克、抖音 AI 搜、智谱、秘塔，以及 ChatGPT、Gemini、Perplexity、Google AI 概览的网页里提问，拿回回答原文和引用来源；有引用标记时区分明确引用和只列出处，缺标记时未知。平台有的，还返回 AI 实际搜索的词和商品卡。按条付费，没有月费，余额不过期，没采到不收费。这是官方 Python 客户端，没有第三方依赖。

适合做 AI 搜索（GEO）监测、品牌提及和竞品对比、引用来源分析。下面的演示代码不用注册就能跑：演示 Key 返回[每个平台一条存好的真实回答](https://www.askcrawl.com/zh/docs/quickstart/?ref=askcrawl-python&utm_source=askcrawl-python#demo)。

<!-- trial-zh:start -->
新账户送 `$0.20` 试用额度，用在单条（含截图、深度思考这些附加项）不超过 `$0.03` 的采集上，分批约够 111 条 ChatGPT 网页回答，或 10 条豆包 App。
<!-- trial-zh:end -->

**和豆包、DeepSeek 这类官方接口的区别：** 官方接口给的是模型对一次调用的回答；AskCrawl 给的是用户在网页和 App 里看到的回答，连同来源，平台有的还带搜索词和商品卡，所有入口用一个 Key、一种格式。差多少看平台：2026 年 12 月 10 日同一时刻两边各问，Perplexity 网页引用的网址，33% 也出现在它的官方接口里，网页自己再问一次约 75% 会重复；DeepSeek App 和官方接口引用的网址重合 16%，App 自己问两次是 24%。[384 条数据可下载](https://www.askcrawl.com/zh/research/web-vs-api/?ref=askcrawl-python&utm_source=askcrawl-python)。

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
print([s["url"] for s in answer["citations"] if s["cited"]])  # 正文明确引用的网页
```

### 采自己的问题

在[控制台](https://www.askcrawl.com/zh/console/keys/?ref=askcrawl-python&utm_source=askcrawl-python)建 Key，再运行 `export ASKCRAWL_API_KEY="你的 Key"`。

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

能。豆包、元宝和千问 App 的回答带商品卡时，AskCrawl 会在 `products` 里返回平台给出的商品名、价格、店铺和链接。

### 一个接口能同时看 ChatGPT、Gemini 和豆包、DeepSeek 吗？

能。AskCrawl 的所有入口用同一个 Key、同一种返回格式，把平台编号写在一起就行：`["chatgpt.web", "gemini.web", "doubao.app", "deepseek.app"]`。

### 平台和单价

<!-- platforms-zh:start -->
来源标记 `cited` 为 true 表示明确引用，false 表示只列出处，null 或缺失表示未知。基础版单价，按美元结算；人民币是参考价，按 2026-12-22 的汇率 1 美元约 6.7 元折算。

| 平台 | 在哪提问 | 编号 | 带什么 | 每条 | 每千条 |
|---|---|---|---|--:|--:|
| ChatGPT 网页 | 网页 | `chatgpt.web` | 来源和引用标记、搜索词、商品卡、完整版可加截图、截到才加 `$0.0005` | `$0.0018`（约 ¥0.012） | `$1.80`（约 ¥12） |
| Gemini 网页 | 网页 | `gemini.web` | 来源和引用标记、可加截图、截到才加 `$0.0005` | `$0.00225`（约 ¥0.015） | `$2.25`（约 ¥15） |
| Perplexity 网页 | 网页 | `perplexity.web` | 来源和引用标记、搜索词 | `$0.0032`（约 ¥0.021） | `$3.20`（约 ¥21） |
| Google AI 概览 | 网页 | `google.ai_overview` | 来源（完整版有引用标记） | `$0.0016`（约 ¥0.011） | `$1.60`（约 ¥11） |
| Google AI Mode | 网页 | `google.ai_mode` | 来源和引用标记、商品卡、可加截图、截到才加 `$0.0005` | `$0.0031`（约 ¥0.021） | `$3.10`（约 ¥21） |
| DeepSeek 官方接口 | 官方接口 | `deepseek.api` | 来源和引用标记、搜索词 | `$0.0064`（约 ¥0.043） | `$6.40`（约 ¥43） |
| DeepSeek 网页 | 网页 | `deepseek.web` | 来源和引用标记、搜索词（要开深度思考，每条加 `$0.0191`）、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 豆包网页 | 网页 | `doubao.web` | 来源和引用标记、搜索词、商品卡、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 豆包网页（未登录） | 网页 | `doubao.web_signed_out` | 来源、搜索词 | `$0.00625`（约 ¥0.042） | `$6.25`（约 ¥42） |
| 元宝网页 | 网页 | `yuanbao.web` | 来源和引用标记、商品卡、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 千问网页 | 网页 | `qwen.web` | 来源、搜索词 | `$0.00625`（约 ¥0.042） | `$6.25`（约 ¥42） |
| 千问网页（可截图） | 网页 | `qwen.web_screenshot` | 来源和引用标记、搜索词、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 文心网页 | 网页 | `ernie.web` | 来源 | `$0.0021`（约 ¥0.014） | `$2.10`（约 ¥14） |
| 文心网页（可截图） | 网页 | `ernie.web_screenshot` | 来源、商品卡、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| Kimi 网页 | 网页 | `kimi.web` | 来源和引用标记、搜索词、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 智谱 | 网页 | `zhipu.web` | 来源和引用标记、搜索词 | `$0.0634`（约 ¥0.425） | `$63.40`（约 ¥425） |
| 秘塔 | 网页 | `metaso.web` | 来源和引用标记、搜索词 | `$0.0634`（约 ¥0.425） | `$63.40`（约 ¥425） |
| 讯飞星火 | 网页 | `spark.web` | 来源、搜索词 | `$0.0634`（约 ¥0.425） | `$63.40`（约 ¥425） |
| 蚂蚁阿福 | 网页 | `afu.web` | 来源和引用标记、搜索词、可加截图、截到才加 `$0.0191` | `$0.0221`（约 ¥0.148） | `$22.10`（约 ¥148） |
| 百度 AI 搜索 | 网页 | `baidu.ai_search` | 来源和引用标记、搜索词 | `$0.00625`（约 ¥0.042） | `$6.25`（约 ¥42） |
| 必应国内版 AI 回答 | 网页 | `bing_cn.ai_search` | 来源和引用标记、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 夸克搜索 | 网页 | `quark.search` | 来源和引用标记、搜索词、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 夸克对话 | 网页 | `quark.chat` | 来源、搜索词、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 微博智搜 | 网页 | `weibo.ai_search` | 来源和引用标记、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 抖音 AI 搜 | 网页 | `douyin.ai_search` | 搜索词（要开深度思考，每条加 `$0.0191`）、可加截图、截到才加 `$0.0191` | `$0.0253`（约 ¥0.170） | `$25.30`（约 ¥170） |
| 小红书点点 | 平台内嵌 | `xiaohongshu.diandian` | 来源 | `$0.1057`（约 ¥0.708） | `$105.70`（约 ¥708） |
| 小红书点点（网页） | 网页 | `xiaohongshu.diandian_web` | 来源、可加截图、截到才加 `$0.0191` | `$0.2113`（约 ¥1.4） | `$211.30`（约 ¥1416） |
| 知乎直答 | 平台内嵌 | `zhihu.zhida` | 来源和引用标记 | `$0.00765`（约 ¥0.051） | `$7.65`（约 ¥51） |
| 豆包 App | 手机 App | `doubao.app` | 来源和引用标记、搜索词、商品卡、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 元宝 App | 手机 App | `yuanbao.app` | 来源和引用标记、商品卡、可加官方分享长图及平台分享链接、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 千问 App | 手机 App | `qwen.app` | 来源和引用标记、商品卡、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| DeepSeek App | 手机 App | `deepseek.app` | 来源和引用标记、搜索词（要开深度思考，每条加 `$0.0191`）、可加官方分享页截图及平台分享链接、截到才加 `$0.0191` | `$0.0221`（约 ¥0.148） | `$22.10`（约 ¥148） |
| Kimi App | 手机 App | `kimi.app` | 来源和引用标记、搜索词、可加截图、截到才加 `$0.0191` | `$0.0191`（约 ¥0.128） | `$19.10`（约 ¥128） |
| 文心 App | 手机 App | `ernie.app` | 来源、商品卡、可加截图、截到才加 `$0.0191` | `$0.0221`（约 ¥0.148） | `$22.10`（约 ¥148） |
| 微信搜一搜 AI | 手机 App | `wechat.ai_search` | 来源和引用标记、可加截图、截到才加 `$0.0191` | `$0.2113`（约 ¥1.4） | `$211.30`（约 ¥1416） |
| 小红书点点（App） | 手机 App | `xiaohongshu.diandian_app` | 来源和引用标记、可加截图、截到才加 `$0.0191` | `$0.2113`（约 ¥1.4） | `$211.30`（约 ¥1416） |
<!-- platforms-zh:end -->

其余平台见上面的[英文表](#platforms-and-prices)。[完整价格](https://www.askcrawl.com/zh/pricing/?ref=askcrawl-python&utm_source=askcrawl-python)。

**能核对的：** 每条回答都带采集时间、登录状态和入口，原始返回可以下载并核对 SHA-256，保存 12 个月。手机 App 用真机提问，豆包、元宝、千问、DeepSeek、Kimi、文心 App 能附图片和平台官方分享链接（元宝给官方分享长图，DeepSeek 截的是手机里打开的分享页，豆包和千问可看 App 整屏），客户自己点开核对。2026 年 11 月 21 日至 12 月 21 日，33 个入口一共提交 17,500 条，采到 16,801 条（96%）；其中 ChatGPT 网页 2,175 条采到 2,175 条，百度 AI 搜索 552 条采到 552 条，DeepSeek 官方接口 885 条采到 876 条，豆包网页（未登录）394 条采到 392 条。[每个入口的条数](https://www.askcrawl.com/zh/research/capture-reliability/?ref=askcrawl-python&utm_source=askcrawl-python)都公开。

### 怎么收费

- **没采到不收费。** 有回答、没出现 AI 回答和拒绝回答的照常收费。没采到的条目仍在结果里，`failure_reason` 写明原因，不会悄悄少一条。
- **重跑不会重复扣费。** 同一个 `idempotency_key` 拿回同一个任务，提交后断线再跑也一样。想重新采，把 `run-1` 改成 `run-2`。
- **`max_price` 是整次的上限**，自动补采也算在内；可能超过就不提交。不想自动补采，传 `retry_failed=0`。
- `run.charged` 是实际花费。没有月费，从预付余额里扣，余额不过期。每种结果怎么收费见[价格页](https://www.askcrawl.com/zh/pricing/?ref=askcrawl-python&utm_source=askcrawl-python#outcomes)。

### 能做什么

| 方法 | 做什么 | 收费 |
|---|---|---|
| `quote(prompts, engines, samples)` | 先看最多花多少钱 | 免费 |
| `ask_many(prompts, engines, samples, max_price=…)` | 一次问多题，逐条取回回答 | 按条 |
| `batch(表格, engines, samples, max_spend=…)`, `again(文件夹)` | 整张表一次跑完，断了接着跑；再跑一轮并对比 | 按条 |
| `ask(…)`, `wait(job_id)`, `answers(job_id)` | 同样的事分步做 | 按条 |
| `jobs()`, `job(id)`, `cancel(id)` | 任务列表、进度、取消 | 免费 |
| `quote_retry(job_id)`, `retry(job_id, quote_id)` | 只补没采到的 | 按条 |
| `judgments(…)`, `recommendations(…)` | 回答推荐了谁，附原句 | 免费 |
| `visibility(job_ids, brand=…)`, `compare(a, b)` | 提及率、引用率和 95% 区间 | 免费 |
| `check_citations(job_ids, urls)` | 哪些回答引用了你的文章，按网址或 `{"url": …, "title": …}` 找，公众号要给标题 | 免费 |
| `suggest_questions(brand, category)` | 客户可能怎么问 AI | 免费 |
| `quote_sites(…)`, `search_sites(…)`, `site_search(id)` | 一个词搜多个平台 | 按次 |
| `call(path, params)` | 查搜索排名，或读取指定网址的正文 | 按次 |
| `create_monitor(…)`, `monitors()`, `monitor_runs(id)`, `run_monitor(id)` | 定期提问，自己设金额上限 | 按条 |
| `answer(id)`, `evidence(id)` | 单条回答；原始返回和校验值 | 免费 |
| `account()`, `catalog()` | 查还可用多少钱，再选平台和档位 | 免费 |
| `request(method, path)` | [OpenAPI](https://www.askcrawl.com/zh/openapi.json) 里的其他接口 |  |

[文档](https://www.askcrawl.com/zh/docs/?ref=askcrawl-python&utm_source=askcrawl-python) · [接口参考](https://www.askcrawl.com/zh/docs/api/?ref=askcrawl-python&utm_source=askcrawl-python) · [价格](https://www.askcrawl.com/zh/pricing/?ref=askcrawl-python&utm_source=askcrawl-python) · [给 AI 助手用（MCP）](https://www.askcrawl.com/zh/docs/mcp/?ref=askcrawl-python&utm_source=askcrawl-python) · [抽样要多少次](https://www.askcrawl.com/zh/docs/sampling/?ref=askcrawl-python&utm_source=askcrawl-python)

For Python integration questions, email support@askcrawl.com. You can reuse the code under the MIT license. Review the [service agreement](https://www.askcrawl.com/terms/?ref=askcrawl-python&utm_source=askcrawl-python) before sending requests. The operator, Aurevant LLC, has no affiliation with the AI platforms.
