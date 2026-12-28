# Eastmark | Next-session equity sentiment

A Python research pipeline for five Hong Kong stocks and five South Korean stocks. For each exchange, it fits a ridge regression to next-session returns, evaluates earlier forecasts and writes a sortable, self-contained HTML report.

**Open [the sample report](sample/report.html) in a browser after downloading.** Every number in `sample/` is fictional. The demo checks the software. Real performance and live provider access remain unverified until a credentialed run. The project does not place orders or recommend positions.

## First run on Windows

Extract the ZIP. Open the folder containing `main.py` in VS Code. In a PowerShell terminal, use Python 3.12 and run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py demo
Start-Process .\output\demo\published\dashboard.html
.\.venv\Scripts\python.exe -m unittest discover -v
```

On macOS or Linux, use the same project root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python main.py demo
python -m unittest discover -v
```

The demo runs without provider credentials or network calls after installation. The included sample is ready to open without installing Python. Click a company to switch charts. Sort by social posts, sentiment or direction. Open **Source coverage and scores** to see each source separately.

## Live collection

1. Copy `.env.example` to `.env`. PowerShell users can run `Copy-Item .env.example .env` once. Use a local editor to set `APIFY_TOKEN` and `EXA_API_KEY`. Environment variables take precedence. Keep personal tokens out of the repository, emails and screenshots.
2. Review the public channels in the file. The initial selections are [StockIntelligence](https://t.me/s/StockIntelligence) and [moneythemestock](https://t.me/s/moneythemestock). These can carry automated recaps and news. Check recent coverage and add relevant public channels as comma-separated usernames where appropriate. Use only data you have permission to collect.
3. Preview the exact provider inputs without making requests. Review limits and current costs in the provider consoles. The live command can consume paid credits. Each run starts four Apify jobs and makes ten Exa searches. Per-actor spending limits requested by the client total USD 4.65. Exa charges are separate. Review the limits in `sentiment/collect.py` before changing the sample sizes.
4. Run live after 09:00 UTC (14:30 India time) and before midnight UTC on a trading day to save a forward prediction. Open the new report. Repeat on subsequent trading days to check earlier predictions and accumulate more history.

```powershell
.\.venv\Scripts\python.exe main.py plan
.\.venv\Scripts\python.exe main.py live
Start-Process .\output\live\published\dashboard.html
```

| Command using an active virtual environment | What happens |
| --- | --- |
| `python main.py demo` | Rebuilds a deterministic fictional archive in memory and generates reports |
| `python main.py plan` | Prints actor IDs, inputs, time bounds and limits without tokens or network access |
| `python main.py live` | Collects provider data, updates the local archive and writes a forecast ledger |
| `python main.py replay` | Rebuilds from the local archive without calling providers or modifying the ledger |
| `python main.py replay --clock seen` | Replays only text available at its first local observation time |
| `python main.py live --clock seen` | Collects again and uses a separate first-observation ledger |

Outputs go to `output/<mode>/<clock>/` by default. Use `--out` to keep separate report versions. The live store defaults to `private/`. Do not run concurrent writers against one store. The code stops for missing keys, failed actor runs and unavailable prices. Check the actor console and saved run IDs before retrying a timed-out request to avoid duplicate charges. Missing text can leave forecasts pending. A previous output file stays on disk after a failed command, so check the timestamp.

## Coverage and providers

| Exchange | Companies and symbols | Social feeds | Currency |
| --- | --- | --- | --- |
| HKEX | Tencent 0700.HK, Alibaba 9988.HK, HSBC 0005.HK, Meituan 3690.HK, Xiaomi 1810.HK | LIHKG and Telegram | HKD |
| KRX | Samsung Electronics 005930.KS, SK hynix 000660.KS, Hyundai Motor 005380.KS, Kia 000270.KS, LG Energy Solution 373220.KS | Naver Finance and Telegram | KRW |

Exa news is a third input for each exchange. The project retains the original prototype’s HK list and English word weights. The old fixed prediction rule, mixed mention counts and automatic synthetic fallbacks were removed.

| Provider or actor ID | Request and fields |
| --- | --- |
| [claude_code_reviewer/lihkg-scraper-en](https://apify.com/claude_code_reviewer/lihkg-scraper-en) | Search by local name, English keyword, ticker, code and cashtag. Up to 25 threads per query. Uses titles and original text when returned. Search results may be title-only. |
| [hgservices/naver-stock-discussion-scraper](https://apify.com/hgservices/naver-stock-discussion-scraper) | Five six-digit board codes, up to 350 posts per board. Excludes automatic price notices. |
| [rel8ble/telegram-channel-scraper](https://apify.com/rel8ble/telegram-channel-scraper) | Public channels, up to 1,000 posts each. Locally matches tickers, cashtags, aliases and company names in the text. Excludes flagged edits. |
| [kestrel/yahoo-finance-price-history](https://apify.com/kestrel/yahoo-finance-price-history) | Daily OHLCV over six months, up to 130 rows per stock. Only completed research snapshots in the expected currency are used. |
| [Exa Search](https://exa.ai/docs/reference/search) | One news query per ticker. Saves the headline and up to two highlights, publication time and URL. Up to ten articles per query. |

The client uses the [Apify run API](https://docs.apify.com/api/v2/actors-runs-post), waits for completion and reads paginated [dataset items](https://docs.apify.com/api/v2/dataset-items-get). Actor availability and schemas can change. Review the saved input, run ID, build ID and diagnostics from the first live collection. No live run IDs or personal tokens are bundled.

A provider request may be padded by a day for timezone boundaries. The client retains publications in the final ten rolling 24-hour periods. Previous runs remain available for training. Busy boards may hit the cap before ten days. Rare tickers may have no matches. The coverage CSV shows the oldest and newest matches, how many days had matches, and how often engagement fields were present. These are samples, not exhaustive counts.

## What the numbers mean

- **Current price** is the latest completed daily close. Support and resistance are the minimum low and maximum high of 20 completed bars. The position field is set to none because the pipeline has no portfolio.
- **Ten-day rankings** count unique social records per ticker. They exclude Exa. Each source has a mean sentiment from −1 to +1. The displayed combined score gives equal weight to each available source mean. Missing sources are flagged. A multi-company post can match multiple assets.
- **Sentiment** uses an English, Chinese and Korean financial lexicon with limited negation handling. Matched terms and text are retained locally. Sarcasm, slang, ambiguous company mentions and automated recaps can distort the signal. A zero score can mean no matched word.
- **Engagement** retains likes, reposts, views and author follower counts where supplied. Missing fields stay null. Telegram channel subscribers and reactions have separate columns. Counts observed during collection could have grown since posting and are excluded from historical model inputs.
- **Prediction** uses only the latest eligible session interval for text features. The wider ten-day ranking can include later posts queued for the next interval. Features comprise 1- and 5-session returns, 10-return volatility, daily price range, relative volume, three sentiment means and three log counts. Missing source means use zero alongside zero counts.
- **Target** is the next observed close divided by today's close minus one. Convert the predicted return back using `predicted_close = close * (1 + predicted_return)`. A positive change is Up, a negative change is Down and zero is Flat. Values are rounded only for display.

## Validation and limitations

The common 09:00 UTC snapshot occurs at 17:00 in Hong Kong and 18:00 in Seoul. Each post joins the first observed bar whose cutoff is at or after its availability. Weekend posts move forward. A stock missing the exchange’s next observed date is skipped for that label. Missing all symbols on a date cannot be distinguished from a holiday without a separate calendar. Suspensions, delayed bars and corporate actions need review. The split guard skips flagged transitions and recently split series.

Each exchange is modeled independently. Every fold holds out a whole origin date. Training uses only earlier origins with outcomes already known by that cutoff. The standardizer and ridge regression with fixed alpha 25 are fitted again at each fold. The target is a fractional return, so pooling does not mix price scales. We also fit the price-only model on the same rows and compare both with a zero-return baseline. No tuning uses the held-out outcomes.

A fold needs at least three training dates, twelve labeled examples and training coverage of both social feeds and news. Dates with no text anywhere on the exchange are excluded from training and evaluation. Individual stocks can have quiet days. A current estimate requires all three sources for that ticker within ten days before the cutoff, adequate training and usable prices. A first ten-day collection often yields very few test dates. Daily observations on different stocks can be correlated. Treat results from short histories as a pilot.

**Publication-time replay** approximates historical availability by published timestamps. A date-only or UTC-midnight Exa result is delayed to the end of the UTC day. Revisions, delayed indexing, selection of surviving posts and revised price data can still bias replay. **First-observation replay** waits until the text was actually recorded locally. On the first run, the newly collected text arrived after the snapshot, so this mode needs repeated collections. It does not reconstruct historical price vintages. Use the prospective ledger to assess predictions actually made in advance.

The first eligible live estimate per ticker and day is frozen. Later runs score it when a new exchange session arrives. A split or missing target bar can make it unscorable. The demo uses simulated weekdays and a deliberately planted weak sentiment effect plus noise. Its scores provide no evidence of financial performance.

## Files to inspect

| Output | Purpose |
| --- | --- |
| `dashboard.html` | Portable React dashboard generated from this run, including coverage, contributions and paired error comparisons |
| `report.html` | Standalone interactive report with observed and estimated closes |
| `report.json` | Rankings, model inputs, exchange and ticker metrics, warnings and checks |
| `rankings.csv` | Per-ticker results and source counts |
| `coverage.csv` | Three rows per ticker with dates, sample size and engagement availability |
| `features.csv` | Point-in-time features with the next close and next return kept as separate labels |
| `validation.csv` | Every historical prediction, training size, last known label, actual close and signed error |
| `forward.csv` | Live ledger of pending and checked predictions, when present |
| `private/runs/` | Local provider request plans, run information and normalized data |
| `private/archive.json` | Merged first-observed posts and first retained closed bars for offline replay |

MAE is mean absolute error. RMSE is root mean squared error. Both are reported in local currency. MAE in basis points averages the absolute error divided by the origin close and multiplies by 10,000. Direction accuracy compares Up, Down and Flat exactly. Compare models on identical dates.

See [the walkthrough](WALKTHROUGH.md) for a short example and submission checklist.
