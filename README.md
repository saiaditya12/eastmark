# Eastmark | Does sentiment improve next session forecasts?

Open **Eastmark.html** after extracting the archive. The self contained dashboard uses fictional data, works offline and requires no credentials. External links require internet access. The downloadable CSV contains the historical predictions and the two baselines.

## Check a saved provider run

From `pipeline`, run `python main.py replay` with your local `private/archive.json`. No API calls are made. Open `output/replay/published/audit.html`. The same audit is generated alongside future live dashboards. The archive stays local.

- **Price history** compares expanding-window ridge forecasts against unchanged closes after at least 20 labeled market dates.
- **Matched text** compares identical ticker dates. A second ridge regression (alpha 25, no intercept) learns from earlier held-out price errors using daily source scores and log counts. Missing sources contribute zero. This exploratory model accepts partial coverage and may have only one prior text observation. Check the source mix and training counts in `benchmark.csv` and `estimates.csv`.
- **Full model** keeps its original history and coverage requirements. The exploratory checks cannot establish its accuracy. Check origin dates for stale closes. Publication-based backtests assume immediate access to the text. Use `python main.py replay --clock seen` for the stricter retrieval clock.

## A two minute review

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

See [pipeline setup, actor IDs and limitations](pipeline/README.md). Copy pipeline/.env.example to pipeline/.env locally and fill in your own credentials. If replacing an older installation, copy only your existing .env into the new pipeline folder. Never commit it or include it in a shared ZIP. Use the published release archive as the clean submission.

From pipeline, run the following with your environment's Python.

- `python main.py doctor` checks local configuration and assets without displaying keys or authenticating.
- `python main.py plan` prints inputs without network access.
- `python main.py live` makes four Apify runs and ten Exa searches. Review billing before use. The requested actor caps sum to USD 4.65. Exa and any other fees are separate. Live availability and data quality remain unverified.
- Open `output/live/published/dashboard.html`. Each successful run writes a new snapshot. Verify the timestamp and source coverage. A failed run can leave an older report on disk.
- `python main.py replay --clock seen` uses the saved archive without another provider request, imposing first observation times. New posts collected after the snapshot can only enter later snapshots. A first run can show no eligible data. Repeat collection over trading days before measuring real performance.

The demo file and any earlier hosted page are fixed examples. The Python command writes a separate portable dashboard. This keeps credentials on the machine running Python. No automatic paid collection is enabled. A ten day scrape is often insufficient for reliable testing. Provider snapshots are private by default and may contain source links. Review before sharing.

## Code map

- [Model walkthrough](pipeline/WALKTHROUGH.md) and [interview notes](INTERVIEW.md)
- `pipeline/sentiment/` contains provider adapters, validation, scoring, ridge estimation, historical comparisons, the forward ledger and HTML export.
- `website/research.jsx` renders the generated dashboard with `Visual.jsx`, `Landing.jsx` and `scene.js`. Run `npm ci`, `npm run build` and `node test-render.mjs` in website if editing the UI. Then regenerate the Python demo. The separate website/dist/index.html is the earlier fixed design prototype. Its data files and verify.mjs are independent of provider reports.
- The CI job runs offline tests after installing dependencies. It never calls the paid APIs.
