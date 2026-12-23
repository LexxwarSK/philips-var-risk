"""Download, clean and load prices."""
import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd
import requests

import config as C

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}"


def fetch(symbol: str, start: str, end: str) -> pd.DataFrame:
    params = {
        "period1": int(pd.Timestamp(start, tz="UTC").timestamp()),
        "period2": int(pd.Timestamp(end, tz="UTC").timestamp()),
        "interval": "1d",
        "events": "div,split",
    }
    r = requests.get(URL.format(symbol), params=params, timeout=30,
                     headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    tz = ZoneInfo(res["meta"]["exchangeTimezoneName"])
    idx = pd.to_datetime([dt.datetime.fromtimestamp(t, tz).date() for t in res["timestamp"]])
    close = res["indicators"]["quote"][0]["close"]
    adj = res["indicators"].get("adjclose", [{"adjclose": close}])[0]["adjclose"]
    out = pd.DataFrame({"close": close, "adj": adj}, index=idx)
    return out[~out.index.duplicated(keep="last")]


def adjust_share_dividends(price: pd.Series, dividends=None) -> pd.Series:
    """Scale prices before each ex-date by n / (n + 1)."""
    out = price.copy()
    for day, n in (dividends or C.SHARE_DIVIDENDS).items():
        out.loc[out.index < day] *= n / (n + 1)
    return out


def update(end: str | None = None) -> pd.DataFrame:
    """Refresh data/prices.csv. Only completed sessions are kept."""
    end = end or str(dt.date.today())
    cols = {}
    for name, sym in C.TICKERS.items():
        px = fetch(sym, C.START, end)
        cols[name] = px["adj"]
        if name == "PHG":
            cols["PHG"] = adjust_share_dividends(px["adj"])
            cols["PHG_close"] = px["close"]
    df = pd.concat(cols, axis=1, sort=True)
    df = df[df.index < end]
    df = df[df["PHG"].notna()]          # New York trading days drive the calendar
    df.index.name = "date"
    df.round(6).to_csv(C.DATA / "prices.csv")
    return df


def load() -> pd.DataFrame:
    return pd.read_csv(C.DATA / "prices.csv", index_col="date", parse_dates=True)


def returns(prices: pd.DataFrame, col: str = "PHG") -> pd.Series:
    """Simple daily returns: they map one-to-one to the P&L of a cash position."""
    return prices[col].dropna().pct_change().dropna()


def events(prices: pd.DataFrame) -> pd.DataFrame:
    """Hand-checked causes of the largest moves, joined with the actual returns."""
    ev = pd.read_csv(C.DATA / "events.csv", parse_dates=["date"])
    ev["return"] = returns(prices).reindex(ev["date"]).to_numpy()
    ev["market"] = returns(prices, "SPX").reindex(ev["date"]).to_numpy()
    return ev


if __name__ == "__main__":
    print(update().tail())
