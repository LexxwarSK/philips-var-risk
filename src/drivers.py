"""Where the risk comes from: currency, market, jumps, scenarios, peers."""
import numpy as np
import pandas as pd

import config as C
from . import models


def fx_decomposition(prices: pd.DataFrame, window=None) -> pd.DataFrame:
    """Split weekly PHG risk into the Amsterdam share, EUR/USD and timing.

    Weekly, because Amsterdam closes 4.5 hours before New York. On daily data that
    gap creates noise that looks like risk.
    Contribution = cov(component, total) / var(total); contributions add up to 100%.
    """
    w = prices[["PHG", "PHIA", "EURUSD"]].ffill().resample("W-WED").last()
    r = np.log(w).diff().dropna()
    if window:
        r = r.iloc[-window:]
    r["Timing gap"] = r["PHG"] - r["PHIA"] - r["EURUSD"]
    r = r.rename(columns={"PHIA": "Philips share (EUR)", "EURUSD": "EUR/USD"})
    parts = ["Philips share (EUR)", "EUR/USD", "Timing gap"]
    total = r["PHG"].var()
    vol = r["PHG"].std() * np.sqrt(52)
    out = pd.DataFrame({
        "Stand-alone vol": r[parts].std() * np.sqrt(52),
        "Share of risk": [r[p].cov(r["PHG"]) / total for p in parts],
    }, index=parts)
    out["Vol contribution"] = out["Share of risk"] * vol
    return out


def weekly_components(prices):
    w = prices[["PHG", "PHIA", "EURUSD"]].ffill().resample("W-WED").last()
    return np.log(w).diff().dropna()


def market_split(prices, window=None, level=0.99):
    """Beta to the S&P 500 and what is left after hedging it."""
    r = prices[["PHG", "SPX"]].dropna().pct_change().dropna()
    if window:
        r = r.iloc[-window:]
    beta = r["PHG"].cov(r["SPX"]) / r["SPX"].var()
    r2 = r["PHG"].corr(r["SPX"]) ** 2
    hedged = r["PHG"] - beta * r["SPX"]
    return {"beta": beta, "r2": r2,
            "var": models.historical(r["PHG"], level)[0],
            "var_hedged": models.historical(hedged, level)[0]}


def jump_concentration(r: pd.Series, n=20) -> pd.DataFrame:
    """Cumulative share of total squared returns explained by the largest days."""
    sq = (r**2).sort_values(ascending=False)
    return pd.DataFrame({"days": np.arange(1, len(sq) + 1), "share": sq.cumsum().to_numpy() / sq.sum()})


HYPOTHETICAL = [
    # name, share move in EUR, EUR/USD move  (author's assumptions)
    ("Guidance cut, dollar flat", -0.15, 0.00),
    ("Guidance cut and euro down 3%", -0.15, -0.03),
    ("New US tariffs on EU medtech", -0.10, -0.02),
    ("Euro falls 5%, share flat", 0.00, -0.05),
    ("New product recall", -0.25, 0.00),
]

WINDOWS = [
    ("COVID crash", "2020-02-19", "2020-03-23"),
    ("Recall and profit warnings", "2021-06-11", "2022-10-13"),
    ("Tariff shock", "2025-04-02", "2025-04-08"),
]


def stress(prices, events) -> pd.DataFrame:
    p = prices["PHG"]
    r = p.pct_change()
    rows = [("Hypothetical", n, (1 + a) * (1 + b) - 1, f"Share {a:+.0%}, EUR/USD {b:+.0%}")
            for n, a, b in HYPOTHETICAL]
    for n, a, b in WINDOWS:
        rows.append(("Period replay", n, p.loc[:b].iloc[-1] / p.loc[:a].iloc[-1] - 1, f"{a} to {b}"))
    worst = events[events["direction"] == "down"].nsmallest(5, "return")
    for e in worst.itertuples():
        rows.append(("One-day replay", e.label, r.loc[e.date], f"{e.date:%d %b %Y}"))
    return pd.DataFrame(rows, columns=["Type", "Scenario", "Move", "Detail"])


def peers(prices, level=0.99) -> pd.DataFrame:
    """Same dates for all three, each in its own trading currency."""
    p = prices[["PHG", "GEHC", "SHL", "SPX"]].dropna()
    r = p.pct_change().dropna()
    names = {"PHG": "Philips", "GEHC": "GE HealthCare", "SHL": "Siemens Healthineers"}
    rows = {}
    for k, name in names.items():
        x = r[k]
        var, es = models.historical(x, level)
        rows[name] = {
            "Annual volatility": x.std() * np.sqrt(252), "VaR 99%": var, "ES 99%": es,
            "Worst day": x.min(), "Max drawdown": (p[k] / p[k].cummax() - 1).min(),
            "Excess kurtosis": x.kurt(), "Beta to S&P 500": x.cov(r["SPX"]) / r["SPX"].var(),
            "Days beyond 5%": int((x.abs() > 0.05).sum()),
        }
    return pd.DataFrame(rows).T


def breach_causes(prices, var: pd.Series, level=0.99, window=C.WINDOW) -> pd.DataFrame:
    """Was a VaR breach a market day or a Philips day?

    Market day: the S&P 500 broke its own historical VaR on the same day, or
    beta x S&P 500 move explains at least half of the Philips loss.
    """
    r = prices[["PHG", "SPX"]].dropna().pct_change().dropna()
    beta = (r["PHG"].rolling(window).cov(r["SPX"]) / r["SPX"].rolling(window).var()).shift(1)
    spx_var = -r["SPX"].rolling(window).quantile(1 - level).shift(1)
    d = pd.DataFrame({"return": r["PHG"], "var": var, "market": r["SPX"],
                      "beta part": beta * r["SPX"], "spx var": spx_var}).dropna()
    d = d[d["return"] < -d["var"]].copy()
    d["multiple"] = -d["return"] / d["var"]
    market = (d["market"] < -d["spx var"]) | (d["beta part"] / d["return"] >= 0.5)
    d["cause"] = np.where(market, "Market", "Company")
    return d
