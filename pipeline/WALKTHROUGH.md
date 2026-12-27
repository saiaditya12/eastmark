# How to explain the pipeline

Imagine the last close is 100. A post appears at 08:58 UTC and another at 09:02. The model for today’s 09:00 snapshot can use the first post. The second waits for the next observed session. If the model estimates a return of 0.004, the next close estimate is 100.40. If the next close is 100.10, the absolute error is 0.30. The direction was correct even though simply keeping 100 would have produced a smaller error of 0.10.

## Follow one ticker through the code

1. Open `sentiment/universe.py`. The stock symbol, local name and aliases identify relevant messages.
2. Open `sentiment/collect.py` and `sentiment/normalize.py`. Four Apify jobs supply social data and price bars. Exa supplies news. Normalize timestamps to UTC and retain the first copy of each source ID for each stock.
3. Read `sentiment/lexicon.py`. Words contribute positive or negative weights. The function returns the score and matching terms. This classifier uses written rules. The following price model learns from data.
4. In `sentiment/features.py`, compare `daily` with `stats`. The first describes an interval between two snapshots. The second describes the ten-day ranking window.
5. In `sentiment/model.py`, find `training_set` and `fit_predict`. Ridge regression learns coefficients and shrinks them to reduce overfitting. Sentiment and price features enter the fit together.
6. Open `sample/validation.csv`. Filter by one ticker. Confirm that `last_label` is no later than `origin` and `target_date` is later. Compare `predicted`, `price_only` and `unchanged` with `actual`.
7. In `sentiment/ledger.py`, see how earlier forecasts stay frozen when new data arrives.

## What to verify before submission

- Run the tests and inspect the report on your computer. Switch markets, select a company and sort by sentiment.
- Configure your own provider credentials locally. Review costs and actor settings before running live.
- Inspect all 30 rows of the live coverage CSV. Verify real posts, timestamps and relevance for at least one sample from each source. Check missing follower counts and capped channels. Never substitute demo values for gaps.
- Run again after the next session. Compare the actual results to both baselines. Report the test dates and sample sizes even if the sentiment model loses.
- Publish only the reviewed project files to a GitHub or GitLab repository you control. The included ignore rules exclude the default secrets, raw archive and output directories. Check staged files before pushing. Keep any custom output folders private.
- Link the repository and include the actor IDs and sanitized run settings. Give the reviewer a way to use their own credentials. Keep personal keys out of email. Include only permitted, reviewed aggregate outputs and identify the demo clearly.
- Describe the assistance you used accurately and follow the internship’s submission rules.
