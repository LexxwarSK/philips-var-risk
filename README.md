# Philips VaR Lab

A Value-at-Risk project on **Koninklijke Philips N.V.** (NYSE: PHG): nine risk models, a six-year backtest, a Streamlit dashboard and an Excel model with live formulas.

**Live dashboard:** https://philips-var-risk.streamlit.app

> **Question:** Can VaR be trusted when the main danger is news, not everyday volatility?

![Dashboard](docs/dashboard.png)

## What I found

Prices to 21 December 2026, $100,000 position, 99% confidence, 250-day window.

| | |
| --- | --- |
| Historical VaR, one day | **$4,541** (4.5%) |
| Expected Shortfall | $5,210 |
| Lowest and highest of nine models | $4,238 (EWMA) to $6,292 (EVT) |
| Breaches in the backtest | 20, against 15 expected over 1,501 days |
| Worst breach | 28 Oct 2024: a 15.9% loss, 5.5 times that day's VaR |

1. **The model passes the test and still misses the danger.** Historical VaR is not rejected by the Kupiec test (p = 0.22) or the Christoffersen test (p = 0.27). The number of breaches is acceptable. Their size is not.
2. **Most breaches are company-specific.** On 16 of the 20 days the market did not explain the loss. The largest followed a China sales warning, profit warnings and the Respironics recall.
3. **Reacting faster to volatility does not help.** EWMA was broken 29 times and is rejected (p = 0.001). News arrives on calm days, so recent volatility gives no warning.
4. **Ten days hold a quarter of all variance since 2020.** That is 0.6% of trading days.
5. **Models with fat tails do better.** Extreme value theory had 11 breaches and the smallest overshoot (2.4 times VaR), at the cost of a higher average limit.
6. **Cornish-Fisher breaks down.** After the 26.8% jump in April 2024, kurtosis left the range where the formula works. The model had 44 breaches in 2024 alone.
7. **The dollar is a small part of the risk.** EUR/USD adds about 6% of PHG's weekly variance. Hedging the S&P 500 lowers 99% VaR over the full period by about 14%.

**Takeaway:** for a stock like this I would set the daily limit with a fat-tailed model and add a separate stress limit for news days. A repeat of October 2024 would cost $15,946, or 3.5 times today's historical VaR.

![Backtest](docs/backtest.png)
![Jumps](docs/jumps.png)

## Excel model

[`excel/Philips_VaR_Model.xlsx`](excel/Philips_VaR_Model.xlsx) is built by Python and calculated by Excel. Change the position, confidence, window or decay on the first sheet and all nine models, the backtest and the charts follow.

![Excel dashboard](docs/excel.png)

- About 98,000 live formulas. GARCH and EVT parameters are estimated in Python and stored as values.
- The `Python Lab` sheet compares both tools: all nine VaR figures match.
- The `Python Code` sheet shows the model code and a short block for Python in Excel.

## Models

| Model | Idea |
| --- | --- |
| Historical | Quantile of the last 250 returns |
| Normal | Mean and standard deviation |
| Student-t | Fat tails, degrees of freedom from kurtosis |
| Cornish-Fisher | Normal quantile corrected for skew and kurtosis |
| Monte Carlo | Simulated paths with Student-t shocks |
| EWMA | RiskMetrics volatility, decay 0.94 |
| Filtered historical | Past shocks rescaled to current volatility |
| GARCH(1,1)-t | Out-of-sample, refitted every 21 days |
| EVT | Generalised Pareto fitted to the worst 10% of days |

Every forecast uses only data available the day before.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything:

```bash
pip install -r requirements-dev.txt
python run_analysis.py --update   # new prices, models, backtest
python excel/build_excel.py       # new workbook
pytest
```

A rebuilt workbook shows its numbers after Excel opens and recalculates it. The workbook test needs those saved values.

## Structure

```
app.py               dashboard
config.py            settings
run_analysis.py      recalculates outputs/
src/data.py          download and cleaning
src/models.py        VaR and Expected Shortfall
src/backtest.py      Kupiec, Christoffersen, Basel zones
src/drivers.py       currency, market, jumps, stress, peers
src/charts.py        all charts
excel/               workbook and its builder
data/                prices and the event log with sources
tests/               ten checks, including Excel against Python
```

## Data and limits

- **Source:** Yahoo Finance daily prices, January 2020 to 21 December 2026.
- **Correction:** Yahoo does not adjust the New York line for the dividends Philips paid in shares in 2020, 2023 and 2024. I corrected it. Without this step, three ex-dividend days would show false losses of 2% to 4%.
- **Market day rule:** the S&P 500 broke its own VaR that day, or beta explains at least half of the loss. A different rule would change the 16 of 20.
- **Currency split:** weekly data, because Amsterdam closes before New York.
- **Sample:** 15 expected breaches at 99% is a small number, so the tests have limited power.
- **Stress scenarios:** the five hypothetical shocks are my assumptions, not forecasts.
- One stock, no liquidity cost and no options.

Educational project, not investment advice.

**Author:** Viacheslav Kosianchuk
