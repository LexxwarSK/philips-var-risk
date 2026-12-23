"""Does the model do what it promises? Coverage, clustering and the Basel zones."""
import numpy as np
import pandas as pd
from scipy import stats


def _ll(n0, n1, p):
    out = 0.0
    if n0:
        out += n0 * np.log(1 - p)
    if n1:
        out += n1 * np.log(p)
    return out


def kupiec(hits, level):
    """H0: the breach rate equals 1 - level."""
    n, x, p = len(hits), int(np.sum(hits)), 1 - level
    if x == 0:
        lr = -2 * n * np.log(1 - p)
    else:
        lr = -2 * (_ll(n - x, x, p) - _ll(n - x, x, x / n))
    return lr, stats.chi2.sf(lr, 1)


def christoffersen(hits):
    """H0: a breach today says nothing about a breach tomorrow."""
    h = np.asarray(hits, dtype=int)
    a, b = h[:-1], h[1:]
    n00, n01 = np.sum((a == 0) & (b == 0)), np.sum((a == 0) & (b == 1))
    n10, n11 = np.sum((a == 1) & (b == 0)), np.sum((a == 1) & (b == 1))
    p = (n01 + n11) / len(a)
    p01, p11 = n01 / max(n00 + n01, 1), n11 / max(n10 + n11, 1)
    if p == 0:
        return 0.0, 1.0
    lr = -2 * (_ll(n00 + n10, n01 + n11, p) - _ll(n00, n01, p01) - _ll(n10, n11, p11))
    lr = max(lr, 0.0)
    return lr, stats.chi2.sf(lr, 1)


def basel_zone(breaches_250):
    """Traffic light for 99% VaR over the last 250 days."""
    return "Green" if breaches_250 <= 4 else "Yellow" if breaches_250 <= 9 else "Red"


def table(r: pd.Series, forecasts: pd.DataFrame, level) -> pd.DataFrame:
    rows = []
    for name, var in forecasts.items():
        var = var.dropna()
        rr = r.reindex(var.index)
        hit = (rr < -var).to_numpy()
        lr1, p1 = kupiec(hit, level)
        lr2, p2 = christoffersen(hit)
        rows.append({
            "Model": name, "Days": len(hit), "Expected": len(hit) * (1 - level),
            "Breaches": int(hit.sum()), "Kupiec p": p1, "Independence p": p2,
            "Cond. coverage p": stats.chi2.sf(lr1 + lr2, 2),
            "Average VaR": var.mean(),
            "Worst overshoot": (-rr / var).max(),
            "Breaches, last 250d": int(hit[-250:].sum()),
        })
    return pd.DataFrame(rows).set_index("Model")
