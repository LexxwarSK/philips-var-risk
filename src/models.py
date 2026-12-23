"""Value-at-Risk models. VaR and ES are returned as positive loss fractions."""
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy import stats

import config as C


# ---------- one-day models on a single window of returns ----------
def historical(r, level):
    """Empirical quantile of past returns."""
    r = np.asarray(r)
    var = -np.quantile(r, 1 - level)
    return var, -r[r <= -var].mean()


def normal(r, level):
    """Mean and standard deviation, bell curve."""
    r = np.asarray(r)
    m, s, z = r.mean(), r.std(ddof=1), stats.norm.ppf(1 - level)
    return -(m + z * s), -(m - s * stats.norm.pdf(z) / (1 - level))


def student_df(r):
    """Degrees of freedom from excess kurtosis (method of moments), whole number."""
    k = pd.Series(np.asarray(r)).kurt()
    return int(np.clip(round(4 + 6 / k), 5, 100)) if k > 0 else 100


def student_t(r, level):
    """Fat-tailed version of the normal model."""
    r = np.asarray(r)
    v = student_df(r)
    m, s, q = r.mean(), r.std(ddof=1), stats.t.ppf(1 - level, v)
    scale = s * np.sqrt((v - 2) / v)
    es = scale * stats.t.pdf(q, v) / (1 - level) * (v + q**2) / (v - 1)
    return -(m + q * scale), -(m - es)


def cornish_fisher(r, level):
    """Normal quantile corrected for skewness and kurtosis."""
    s = pd.Series(np.asarray(r))
    m, sd, sk, k = s.mean(), s.std(), s.skew(), s.kurt()
    z = stats.norm.ppf(1 - level)
    # average of z, z^2 and z^3 in the tail below z
    f = stats.norm.pdf(z) / (1 - level)
    e1, e2, e3 = -f, 1 - z * f, -(z**2 + 2) * f

    def expand(a, b, c):
        return a + (b - 1) * sk / 6 + (c - 3 * a) * k / 24 - (2 * c - 5 * a) * sk**2 / 36

    return -(m + expand(z, z**2, z**3) * sd), -(m + expand(e1, e2, e3) * sd)


def ewma_vol(r: pd.Series, lam=C.LAMBDA, seed_days=C.WINDOW) -> pd.Series:
    """Volatility forecast for each day using only earlier returns.

    The extra last value is the forecast for the next trading day.
    """
    x = r.to_numpy()
    v = np.empty(len(x) + 1)
    v[0] = x[:seed_days].var(ddof=1)
    for i, ri in enumerate(x):
        v[i + 1] = lam * v[i] + (1 - lam) * ri**2
    idx = r.index.append(pd.DatetimeIndex([r.index[-1] + pd.offsets.BDay()]))
    return pd.Series(np.sqrt(v), index=idx)


def ewma(r: pd.Series, level, lam=C.LAMBDA):
    s, z = ewma_vol(r, lam).iloc[-1], stats.norm.ppf(1 - level)
    return -z * s, s * stats.norm.pdf(z) / (1 - level)


def filtered_historical(r: pd.Series, level, lam=C.LAMBDA, window=C.WINDOW):
    """Historical simulation after rescaling past shocks to today's volatility."""
    vol = ewma_vol(r, lam)
    shocks = (r / vol.iloc[:-1]).iloc[-window:] * vol.iloc[-1]
    return historical(shocks, level)


# ---------- Monte Carlo ----------
def frozen_uniforms(paths=C.MC_PATHS, days=C.HORIZON, seed=C.SEED):
    """The same random numbers are stored in the workbook, so both tools agree."""
    return np.random.default_rng(seed).uniform(1e-6, 1 - 1e-6, (paths, days)).round(6)


def monte_carlo_paths(r, u):
    """Compounded returns, Student-t shocks. Shape: paths x days."""
    r = np.asarray(r)
    v = student_df(r)
    shocks = stats.t.ppf(u, v) * np.sqrt((v - 2) / v) * r.std(ddof=1) + r.mean()
    return np.cumprod(1 + shocks, axis=1) - 1


def monte_carlo(r, level, days=1, u=None):
    return historical(monte_carlo_paths(r, frozen_uniforms() if u is None else u)[:, days - 1], level)


# ---------- GARCH and extreme value theory (Python only) ----------
def fit_garch(r):
    from arch import arch_model
    return arch_model(np.asarray(r) * 100, mean="Constant", vol="GARCH", p=1, q=1, dist="t").fit(disp="off")


def garch_path(r: pd.Series, start=C.WINDOW, refit=21) -> pd.DataFrame:
    """Out-of-sample GARCH(1,1)-t forecasts, expanding window, refitted monthly."""
    x = r.to_numpy() * 100
    rows = []
    for t in range(start, len(x) + 1):
        if (t - start) % refit == 0:
            f = fit_garch(r.iloc[:t])
            mu, om, al, be, nu = f.params.to_numpy()
            h = f.conditional_volatility[-1] ** 2
            last = x[t - 1]
        else:
            last = x[t - 1]
        h = om + al * (last - mu) ** 2 + be * h
        rows.append((mu / 100, np.sqrt(h) / 100, nu))
    idx = r.index[start:].append(pd.DatetimeIndex([r.index[-1] + pd.offsets.BDay()]))
    return pd.DataFrame(rows, index=idx, columns=["mu", "sigma", "nu"])


def garch_var(path: pd.DataFrame, level):
    q = stats.t.ppf(1 - level, path["nu"])
    v = path["nu"]
    k = np.sqrt((v - 2) / v) * path["sigma"]
    es = k * stats.t.pdf(q, v) / (1 - level) * (v + q**2) / (v - 1) - path["mu"]
    return -(path["mu"] + q * k), es


def fit_evt(r, tail=0.10):
    """Generalised Pareto fitted to the worst `tail` share of losses."""
    loss = -np.asarray(r)
    u = np.quantile(loss, 1 - tail)
    exc = loss[loss > u] - u
    xi, _, beta = stats.genpareto.fit(exc, floc=0)
    return u, xi, beta, len(exc) / len(loss)


def evt_path(r: pd.Series, start=C.WINDOW, refit=21) -> pd.DataFrame:
    rows = []
    for t in range(start, len(r) + 1):
        if (t - start) % refit == 0:
            p = fit_evt(r.iloc[:t])
        rows.append(p)
    idx = r.index[start:].append(pd.DatetimeIndex([r.index[-1] + pd.offsets.BDay()]))
    return pd.DataFrame(rows, index=idx, columns=["u", "xi", "beta", "share"])


def evt_var(p: pd.DataFrame, level):
    var = p["u"] + p["beta"] / p["xi"] * (((1 - level) / p["share"]) ** -p["xi"] - 1)
    return var, (var + p["beta"] - p["xi"] * p["u"]) / (1 - p["xi"])


# ---------- rolling forecasts for the backtest ----------
def rolling(r: pd.Series, level, window=C.WINDOW, lam=C.LAMBDA, garch=None, evt=None) -> pd.DataFrame:
    """One-day VaR for every day, using only information from the day before."""
    x = r.to_numpy()
    w = sliding_window_view(x, window)[:-1]
    z = stats.norm.ppf(1 - level)
    m, s = w.mean(1), w.std(1, ddof=1)
    sk, k = stats.skew(w, axis=1, bias=False), stats.kurtosis(w, axis=1, bias=False)
    with np.errstate(divide="ignore"):
        v = np.where(k > 0, np.clip(np.round(4 + 6 / k), 5, 100), 100)
    cf = z + (z**2 - 1) * sk / 6 + (z**3 - 3 * z) * k / 24 - (2 * z**3 - 5 * z) * sk**2 / 36
    vol = ewma_vol(r, lam, window).to_numpy()
    std_shock = sliding_window_view(x / vol[:-1], window)[:-1]
    out = pd.DataFrame({
        "Historical": -np.quantile(w, 1 - level, axis=1),
        "Normal": -(m + z * s),
        "Student-t": -(m + stats.t.ppf(1 - level, v) * np.sqrt((v - 2) / v) * s),
        "Cornish-Fisher": -(m + cf * s),
        "EWMA": -z * vol[window:-1],
        "Filtered historical": -np.quantile(std_shock, 1 - level, axis=1) * vol[window:-1],
    }, index=r.index[window:])
    if garch is not None:
        out["GARCH-t"] = garch_var(garch, level)[0]
    if evt is not None:
        out["EVT"] = evt_var(evt, level)[0]
    return out


def current(r: pd.Series, level, window=C.WINDOW, lam=C.LAMBDA, garch=None, evt=None) -> pd.DataFrame:
    """Forecast for the next trading day, all models."""
    w = r.iloc[-window:]
    rows = {
        "Historical": historical(w, level),
        "Normal": normal(w, level),
        "Student-t": student_t(w, level),
        "Cornish-Fisher": cornish_fisher(w, level),
        "Monte Carlo": monte_carlo(w, level),
        "EWMA": ewma(r, level, lam),
        "Filtered historical": filtered_historical(r, level, lam, window),
    }
    if garch is not None:
        a, b = garch_var(garch.iloc[[-1]], level)
        rows["GARCH-t"] = (a.iloc[0], b.iloc[0])
    if evt is not None:
        a, b = evt_var(evt.iloc[[-1]], level)
        rows["EVT"] = (a.iloc[0], b.iloc[0])
    return pd.DataFrame(rows, index=["VaR", "ES"]).T
