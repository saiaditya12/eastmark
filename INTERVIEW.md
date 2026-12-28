# Interview walkthrough

## A short explanation to practice

My question was whether social posts and news improve a simple price forecast. I used a separate model for each exchange and predicted the percentage change to the next observed trading close. I compared three forecasts on exactly the same dates. Those were the previous close, a model using prices alone, and a model that also included sentiment. I kept predictions recorded before the outcome separate from historical simulations. The demo uses synthetic inputs, so I cannot claim real forecasting accuracy.

## Work through one example

Suppose a stock closes at 100. The next close turns out to be 100.10. A forecast of 100.40 has the right direction but misses by 0.30. Reusing the last close misses by only 0.10. This is why direction alone can be misleading.

## Questions worth preparing for

**How does the text become a number?** A multilingual dictionary finds weighted phrases and handles a limited set of negations. The score is tanh of the total weight divided by three. It stays between −1 and 1. A zero can mean conflicting words or no matched words. Counts help distinguish silence from neutral text. The dictionary can miss jokes, slang and references to several companies. Human labeled examples by language would be the next validation step.

**What does the model see?** One and five session returns, ten return volatility, daily price range divided by close, relative volume, and the mean tone and log of one plus count for each of three sources. The model uses the latest session interval. The ten day coverage summary is descriptive. Support and resistance are the rolling 20 session low and high. Engagement fields are audited but excluded from training because later engagement could leak information.

**How does ridge regression work?** Fit a weighted sum of standardized inputs plus an intercept. Minimize squared return errors plus 25 times the sum of squared weights. The penalty discourages extreme weights when inputs overlap. The constant 25 is fixed in advance and has not been optimized. Each contribution is its standardized input times its learned coefficient. Contributions sum with the intercept to the forecast return before rounding.

**How do you avoid looking ahead?** At each 09:00 UTC origin, fit the scaler and model using earlier rows whose next close was already available. Hold the entire exchange date out. Refit for the next date. Publication time can still be optimistic if articles were revised or fetched later. First observed mode is stricter for text. Historical prices and the fixed stock universe can still have revision or selection bias.

**Why might a forecast be pending?** A source may be missing, a price stale, a split recent, or the history too short. The minimum of 12 examples and three training dates is a software guard, not a guarantee of statistical reliability. Review coverage.csv and the notices. No synthetic values fill gaps in a provider run.

**What did the experiment prove?** On synthetic input the difference from the price model was small and uncertain in both exchanges. Real validation requires fresh provider data and repeated forward observations. The ledger records the first eligible forecast per stock and date and scores it on a later run. Never present backtests as issued predictions.

**What would you improve next?** Collect more first observed data, label a stratified set of Chinese, Korean and English examples, compare the dictionary with a multilingual classifier, then evaluate once on an untouched later period. Keep the baseline and coverage rules fixed.

Before the interview, reproduce the demo, trace one row in validation.csv and describe the code and any AI help accurately.
