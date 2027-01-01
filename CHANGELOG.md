# Changelog

## 0.6.1 (2027-01-01)

- Show basic and 100-question prices, a dependency-free HTTP example with a spending cap, and evidence checks. No API changes.

## 0.6.0 (2026-12-30)

- `askcrawl sources FOLDER` quotes unique posts per site. Add `--max-spend` to look them up, resume safely and export public metadata with answer and question counts. A CSV with a `url` column works too.

## 0.5.1 (2026-12-29)

- Use screenshots, locations, thinking mode and tiers with both `ask` and `batch`. Quotes show the screenshot portion. An unsupported option gets a corrected quote command before submission.
- Continue a 0.5.0 batch with its original settings. CSV exports include temporary screenshot links, platform share links and the reported location.

## 0.5.0 (2026-12-29)

- 新命令 `askcrawl batch 题.csv --engines … --samples … --max-spend …`：整张题表一次跑完。先免费报价，超过上限就一单都不提交；自动分单；断了再运行同一条命令接着跑，不重复收费；只补没采到的。结果存成一个文件夹：回答、来源、检索词、缺漏、每个客户花了多少。
- 新命令 `askcrawl again 文件夹`：原样再跑一轮，和上次比哪道题换了推荐对象、引用的网页有什么变化，样本不够的写明说不准。
- 代码里对应 `client.batch` 和 `client.again`。原有的函数和命令没有变化。

- New command `askcrawl batch questions.csv --engines … --samples … --max-spend …`: asks a whole table of questions. It quotes first for free, submits nothing if the batch could cost more than your limit, splits it into jobs, continues after a break without charging twice, and collects only failed answers again. Answers, sources, searches, gaps and the cost per client go to a folder.
- New command `askcrawl again FOLDER`: asks the same batch again and shows which questions changed who they recommend, which pages were used, and which changes have too few samples to tell.
- In code: `client.batch` and `client.again`. Existing functions and commands have not changed.

## 0.4.6 (2026-12-29)

- 每单最多 100 题、500 条回答。20 个客户分 20 单，每单 60 条。元宝 App 提供官方分享长图，DeepSeek App 提供官方分享页截图。
- `ask`、`ask_many` 和 `search_sites` 漏填 `max_price` 或传入 `None` 时，只免费报价并抛出 `TypeError`。不会下单或冻结余额。报价成功后，错误提示会列出总额和可直接复制的上限写法。报价失败时会提示如何重新报价。
- README 先展示免费中文样例、引用状态和推荐依据，再列平台表。

- The examples now reflect the limits of 100 prompts and 500 answers per job. Yuanbao App can provide an official share image and link. DeepSeek App can provide a screenshot of the official share page. Check the selected tier before requesting evidence.
- If `max_price` is missing or `None`, `ask`, `ask_many` and `search_sites` request a free quote and raise `TypeError`. Nothing is submitted or held. The error shows the quoted total and a limit you can copy, or explains how to request a new quote if the quote failed.
- The README shows the free Chinese sample, citation status and recommendation evidence before the platform tables.

## 0.4.4 (2026-12-25)

- README: point MCP CLI setup to the published npm package (`npx -y askcrawl-mcp`) and direct remote MCP (`https://api.askcrawl.com/mcp`). The User-Agent reports `0.4.4`.

## 0.4.3 (2026-12-25)

- Fix `Run.recommendations()` dropping the `limited` count when merging summaries across multiple jobs (also fixes strict `mypy` typing on `RecommendedName`).
- README and package metadata: document full-page screenshots (23 surfaces), conditional `screenshot_if_mentioned` (21 surfaces), platform share links (19 surfaces), 12-month SHA-256 evidence, 31-province / up to 241-country targeting, social search & cited post details, historical citation lookup, OpenAI-compatible and MCP endpoints, and production batch limits in the opening English and Chinese sections. The User-Agent reports `0.4.3`.

## 0.4.2 (2026-12-23)

- A key with a line break at the end, as when it is read from a file, now works. A key with a space or line break inside is refused with a clear message. Before, the error text contained the key itself, so it could end up in your logs: update if you log errors.

## 0.4.1 (2026-12-23)

- README: a Chinese summary near the top, Chinese examples you can run without an account, and a link to [ai-visibility-tracker](https://github.com/askcrawlhq/ai-visibility-tracker).
- The package description says what you get and how you pay.
- Links to the console carry the package name, so we can tell where a sign-up came from. No other code changes.

## 0.4.0 (2026-12-23)

- `ask_many` asks many questions on many platforms in one call. It submits, waits, turns pages, collects failed answers once more and returns every answer, failed ones included with their reason. Running the same call again returns the same job, even if the first run was cut off, and never charges twice. `max_price` covers the whole run.
- The result has `answered`, `failed` and `charged`, and `judgments`, `recommendations`, `citations`, `products` and `to_csv`.
- A command: `askcrawl ask "question" --engine doubao.app`, with `--json` and `--csv`. Without a key it shows saved samples and says so.
- New methods: `jobs`, `cancel`, `quote_retry`, `retry`, `judgments`, `recommendations`, `check_citations`, `suggest_questions`, `quote_sites`, `search_sites` and `site_search`.
- `check_citations` finds articles by URL, by title or by both. `monitors` can be filtered by `end_user`, and `update_monitor` and `run_monitor` accept the `revision` you read, so a change someone else made first is neither overwritten nor run unseen.
- Brand judgments include `limits`: the sentence where the answer states a gap, poor fit or risk, even when it recommends the brand. Names found by `recommendations` now carry `recommendation` and `limits` too, and the summary has `limited`.
- `DEMO_KEY` is exported. Replies have types (`askcrawl.types`).
- `answers(job_id, include_retries=True)` puts collected retries in place of the answers that failed.
- Everything that worked in 0.3.0 works the same.

## 0.3.0 (2026-12-10)

- Monitors (API 1.8.0): `create_monitor`, `monitors`, `monitor`, `update_monitor`, `delete_monitor`, `monitor_runs` and `run_monitor`. A monitor runs the same request daily or weekly and spends money on its own, within the per-run and monthly limits you set.
- Jobs now carry `monitor_id` (None unless a monitor created them).

## 0.2.5 (2026-12-09)

- README: live platform status is on askcrawl.com/engines and in `catalog()`. No code changes; the User-Agent now reports 0.2.5.

## 0.2.4 (2026-12-09)

- README and package description rewritten so it is clear what this is: the official client for the hosted AskCrawl API, which returns AI answers, sources and search queries as JSON. The package calls the remote API and does not scrape anything itself.
- New "How the data is collected / 数据怎么来的" section, and a minimal example showing `text`, `citations` and `search_queries` from one demo request, with real output.
- Keywords updated. No code changes; the User-Agent now reports 0.2.4.

## 0.2.3 (2026-12-06)

- README in English and Chinese (中英双语说明): what the package is, a runnable demo with the public key `ac_DEMO-public-samples-no-charge`, real output and a real answer from the demo job, the list of supported AI platforms, and links to docs and pricing.
- Package summary, keywords and classifiers updated. No code changes; the User-Agent now reports 0.2.3.

## 0.2.2 (2026-12-04)

- First release on PyPI.
