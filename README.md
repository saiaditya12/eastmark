# Eastmark | Does sentiment improve next-session forecasts?

Eastmark estimates the next closing price for five Hong Kong and five South Korean stocks. It collects public discussions through Apify and news through Exa, aligns posts to market sessions in UTC, and tests forecasts in chronological order.

**Start here.** Open [Eastmark.html](Eastmark.html) locally for the interactive demo with synthetic data. The results below come from a separate retrospective study using archived provider data.

## Ten-day study · December 28, 2026 archive

The experimental tone model got **133 of 224 directions correct (59.4%)**, compared with 123 of 224 (54.9%) for the price-only model. It also had slightly lower average price error than both baselines. The evidence is preliminary.

| Market | Test dates | Tone direction | Price-only direction | Unchanged error | Price-only error | Tone error |
|---|---:|---:|---:|---:|---:|---:|
| Hong Kong | 31 | 92/151 (60.9%) | 91/151 (60.3%) | 177.52 bp | 175.06 bp | 173.61 bp |
| South Korea | 15 | 41/73 (56.2%) | 32/73 (43.8%) | 240.22 bp | 260.54 bp | 238.63 bp |

Each model was scored on the same stock dates. Error is the mean absolute difference between the estimate and the next observed close, divided by the starting close. Lower is better. One basis point (bp) equals 0.01%. Direction distinguishes up, down and flat. The pooled percentage gives each stock observation equal weight.

### What the evidence supports

- **Hong Kong.** Telegram and LIHKG both appeared in 24 of 151 test windows. All 13 archived LIHKG records scored zero under the dictionary, so that source contributed no directional signal.
- **South Korea.** Telegram and Exa supplied usable inputs. All Naver posts arrived after the last available Korean close on December 24. None of the 73 test windows had two social sources. Exa news is counted separately.
- **Uncertainty.** The Hong Kong 95% block-bootstrap interval for mean daily improvement over unchanged close was −3.86 to +10.50 bp, which includes zero. Korea had too few dates for this interval. Overlapping windows and stocks sharing dates make the observations dependent.

**The two-social-source requirement remains partially met.** This study measures performance with available inputs. The archive informed model development, so a fresh prospective test is needed to establish whether the improvement persists.

### How the model works

At 09:00 UTC on each origin date, [the ten-day study](pipeline/tone.py) averages dictionary-based tone separately by source over the preceding ten days. Both Telegram and Exa must be present. Ridge regression with a penalty of 25 and no intercept learns weights for these source averages. Missing and neutral tone both contribute zero. The estimate equals the last close multiplied by one plus the predicted return.

Each walk-forward refit uses only earlier stock dates whose next close was known by the forecast cutoff. Historical publication timestamps assume immediate availability. The comparison uses an unchanged-close baseline and a separate ridge model trained on price and volume features.

### Reproduce the study

The repository excludes private provider archives and credentials. The exact figures require the December 28 backfill. New searches can return different records. For a credential-free walkthrough, see [Reproduce locally](#reproduce-locally).

From `pipeline` with dependencies installed and a saved `private/backfill/*/archive.json`, run offline:

```powershell
python tone.py --ten-day
Start-Process .\output\ten-day\results.html
```

Inspect `checks.csv` in the same folder for predictions, actual closes and source coverage. `estimates.csv` contains estimates awaiting outcomes in the archive. Running `python tone.py` without the flag uses shorter Hong Kong session windows and produces different results. The main dashboard uses a separate price-and-sentiment model.

## Optional Groq experiment

From `pipeline`, run `python llm_tone.py` with the saved backfill. Enter your Groq key at the hidden prompt or set `GROQ_API_KEY` locally. No Ollama installation is required. The default sends company identifiers and up to 1,800 characters per LIHKG record to Groq using `openai/gpt-oss-20b`. Only process material you are allowed to share. Each uncached record uses one request and consumes provider quota.

- Review `output/groq/lihkg/review.json` for labels and reasons. The experiment treats unconfirmed claims as zero. A flag is a language classification, not verification.
- Open `output/groq/lihkg/comparison.json` for the matched dictionary and hybrid results. The original archive stays unchanged.
- Use `python llm_tone.py --all` to send eligible records from all sources. Results go to `output/groq/all`. The default is 90 new requests per invocation. Rerun after a limit resets to reuse cached scores. Results appear once the requested set is complete.
- Use `--local` to opt into Ollama. Automated tests mock provider calls. The figures above are dictionary results.

## Check a saved provider run

From `pipeline`, run `python main.py replay` with your local `private/archive.json`. No API calls are made. Open `output/replay/published/audit.html`. The same audit is generated alongside future live dashboards. The archive stays local.

- **Price history** compares expanding-window ridge forecasts against unchanged closes after at least 20 labeled market dates.
- **Matched text** compares identical ticker dates. A second ridge regression (alpha 25, no intercept) learns from earlier held-out price errors using daily source scores and log counts. Missing sources contribute zero. This exploratory model accepts partial coverage and may have only one prior text observation. Check the source mix and training counts in `benchmark.csv` and `estimates.csv`.
- **Full model** keeps its original history and coverage requirements. The exploratory checks cannot establish its accuracy. Check origin dates for stale closes. Publication-based backtests assume immediate access to the text. Use `python main.py replay --clock seen` for the stricter retrieval clock.

## A two-minute demo review

1. Select Hong Kong or South Korea. Pick a company in the ranking. Compare its last close with the next session estimate.
2. Expand **What moved this estimate?** to see the baseline and signed contributions from price features, the local forum, Telegram and Exa. These are terms in an equation, not causal explanations.
3. Open each source to inspect timestamps, matched terms, missing engagement fields and coverage. Chinese and Korean demo phrases have English translations. Provider snapshots show matched terms and available HTTPS links, without republishing full posts.
4. Click **Results**. Compare forecasts made on identical test dates. Check the separate forward record before drawing conclusions.

## Reproduce locally

Run from the extracted Eastmark folder in Windows PowerShell with Python 3.12 or 3.13.

```powershell
Set-Location .\pipeline
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe main.py demo
Start-Process .\output\demo\published\dashboard.html
```

On Linux or macOS use python3 -m venv .venv, then .venv/bin/python for the same commands. The prebuilt React bundle is included. No Node installation is needed to generate dashboards.

## What the demo shows

| Simulated exchange | Dates | Forecasts | Direction correct | Mean error reduction versus prices only | Approximate 95% range |
|---|---:|---:|---:|---:|---:|
| Hong Kong | 81 | 405 | 53.83% | +1.35 bp | −1.94 to +4.97 bp |
| South Korea | 81 | 405 | 51.85% | −0.32 bp | −2.28 to +1.49 bp |

Both ranges include zero. The test demonstrates the evaluation procedure. It gives no evidence about real markets. The generator deliberately links sentiment and returns. One basis point is 0.01% of the last close.

For each company and origin, subtract the full model's absolute error from the baseline's absolute error and divide by the origin close. Multiply by 10,000. Average within each date and then across dates. The interval uses 2,000 circular resamples of blocks of five test dates with seed 2026. It is conditional on the observed predictions and the chosen block length. Fewer than 20 dates suppress the interval. The table of raw MAE metrics weights each stock observation equally, which can differ from equal weighting by date when coverage varies.

## Run with provider data

See [pipeline setup, actor IDs and limitations](pipeline/README.md). Copy pipeline/.env.example to pipeline/.env locally and fill in your own credentials. If replacing an older installation, copy only your existing .env into the new pipeline folder. Never commit it or include it in a shared ZIP.

From pipeline, run the following with your environment's Python.

- `python main.py doctor` checks local configuration and assets without displaying keys or authenticating.
- `python main.py plan` prints inputs without network access.
- `python main.py live` makes four Apify runs and ten Exa searches. Review billing before use. The requested actor caps sum to USD 4.65. Exa and any other fees are separate. Verify coverage after each run.
- `python backfill.py` requests older Telegram and LIHKG posts and up to 50 Exa searches using the saved prices. It can incur additional charges. The optional `python tone.py --ten-day --forums` can make up to 20 more Exa searches. The reported study excludes that search.
- Open `output/live/published/dashboard.html`. Each successful run writes a new snapshot. Verify the timestamp and source coverage. A failed run can leave an older report on disk.
- `python main.py replay --clock seen` uses the saved archive without another provider request, imposing first observation times. New posts collected after the snapshot can only enter later snapshots. A first run can show no eligible data. Repeat collection over trading days before measuring real performance.

The demo file and any earlier hosted page are fixed examples. The Python command writes a separate portable dashboard. This keeps credentials on the machine running Python. No automatic paid collection is enabled. A ten day scrape is often insufficient for reliable testing. Provider snapshots are private by default and may contain source links. Review before sharing.

## Code map

- [Model walkthrough](pipeline/WALKTHROUGH.md) and [interview notes](INTERVIEW.md)
- `pipeline/sentiment/` contains provider adapters, validation, scoring, ridge estimation, historical comparisons, the forward ledger and HTML export.
- `website/research.jsx` renders the generated dashboard with `Visual.jsx`, `Landing.jsx` and `scene.js`. Run `npm ci`, `npm run build` and `node test-render.mjs` in website if editing the UI. Then regenerate the Python demo. The separate website/dist/index.html is the earlier fixed design prototype. Its data files and verify.mjs are independent of provider reports.
- The CI job runs offline tests after installing dependencies. It never calls the paid APIs.
