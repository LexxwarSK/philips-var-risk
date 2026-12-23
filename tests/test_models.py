import numpy as np
import pandas as pd
import pytest
from scipy import stats

import config as C
from src import backtest, data, drivers, models


@pytest.fixture(scope="module")
def prices():
    return data.load()


@pytest.fixture(scope="module")
def r(prices):
    return data.returns(prices)


@pytest.fixture(scope="module")
def normal_sample():
    x = np.random.default_rng(0).standard_normal(200_000) * 0.02
    return pd.Series(x, index=pd.bdate_range("1900-01-01", periods=len(x)))


def test_all_simple_models_agree_on_normal_data(normal_sample):
    want_var, want_es = 0.02 * 2.3263, 0.02 * 2.6652
    for f in (models.historical, models.normal, models.student_t, models.cornish_fisher):
        var, es = f(normal_sample, .99)
        assert var == pytest.approx(want_var, rel=.03), f.__name__
        assert es == pytest.approx(want_es, rel=.03), f.__name__


def test_shortfall_is_never_below_var(r):
    cur = models.current(r, .99)
    assert (cur.ES >= cur.VaR).all()


def test_rolling_forecast_does_not_look_ahead(r):
    changed = r.copy()
    changed.iloc[-1] = -0.5
    a, b = models.rolling(r, .99), models.rolling(changed, .99)
    pd.testing.assert_frame_equal(a, b)


def test_kupiec_known_value():
    # 250 days, 8 breaches at 99%: textbook LR = 7.73
    hits = np.r_[np.ones(8), np.zeros(242)]
    lr, p = backtest.kupiec(hits, .99)
    assert lr == pytest.approx(7.73, abs=.01)
    assert p == pytest.approx(stats.chi2.sf(7.73, 1), abs=1e-3)


def test_christoffersen_catches_clusters():
    spread = np.zeros(1000); spread[::100] = 1
    cluster = np.zeros(1000); cluster[500:510] = 1
    assert backtest.christoffersen(spread)[1] > .05
    assert backtest.christoffersen(cluster)[1] < .001


def test_share_dividend_fix_restores_parity(prices):
    """After the correction PHG tracks PHIA x EUR/USD with no lasting drift."""
    p = prices[["PHG", "PHIA", "EURUSD"]].dropna()
    gap = np.log(p.PHG / (p.PHIA * p.EURUSD)).groupby(p.index.year).median()
    assert gap.abs().max() < .005


def test_fx_parts_add_up(prices):
    assert drivers.fx_decomposition(prices)["Share of risk"].sum() == pytest.approx(1)


def test_events_are_the_largest_moves(prices, r):
    ev = data.events(prices)
    assert set(ev.date) == set(r.abs().nlargest(len(ev)).index)
    assert ((ev["return"] > 0) == (ev.direction == "up")).all()


def test_workbook_matches_python(r):
    load_workbook = pytest.importorskip("openpyxl").load_workbook
    wb = load_workbook(C.ROOT / "excel" / "Philips_VaR_Model.xlsx", data_only=True)
    cur = models.current(r, .99, garch=pd.read_csv(C.OUT / "garch_path.csv", index_col=0),
                         evt=pd.read_csv(C.OUT / "evt_path.csv", index_col=0))
    for name, var, es in wb["Models"].iter_rows(min_row=8, max_row=16, min_col=2, max_col=4, values_only=True):
        assert var == pytest.approx(cur.VaR[name], abs=1e-6), name
        assert es == pytest.approx(cur.ES[name], abs=1e-6), name


def test_python_in_excel_snippet(r):
    code = (C.ROOT / "excel" / "python_in_excel.py").read_text()
    book = {"Confidence": .99, "Window": 250, "Position": 100_000}
    ns = {"xl": lambda a: book[a] if a in book else pd.DataFrame(r.to_numpy())}
    lines = code.strip().splitlines()
    exec("\n".join(lines[:-1]), ns)
    assert eval(lines[-1], ns) == [round(v * 100_000) for v in models.historical(r.iloc[-250:], .99)]
    assert f"C{5 + len(r)}" in code
