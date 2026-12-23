"""Philips VaR Lab. Run: streamlit run app.py"""
import pandas as pd
import streamlit as st

import config as C
from src import backtest, charts as ch, data, drivers, models

st.set_page_config("Philips VaR Lab", "📉", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2.6rem;max-width:1360px}
.hero h1{font-size:2.1rem;margin:0;padding:0;letter-spacing:-.02em}
.hero p{color:#93a1b8;margin:.35rem 0 1.1rem;font-size:1.02rem}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:12px;margin-bottom:1rem}
.kpi{background:#121a2b;border:1px solid #22304a;border-radius:12px;padding:16px 18px}
.kpi .l{color:#93a1b8;font-size:.84rem}.kpi .v{color:#e8edf6;font-size:1.75rem;font-weight:650;line-height:1.3}
.kpi .n{color:#93a1b8;font-size:.82rem}
table.score{width:100%;border-collapse:collapse;font-size:.92rem;background:#121a2b;border-radius:12px;overflow:hidden}
.score th{color:#93a1b8;font-weight:500;text-align:right;padding:10px 14px;border-bottom:1px solid #22304a}
.score td{text-align:right;padding:9px 14px;border-bottom:1px solid #1b263b;color:#e8edf6;font-variant-numeric:tabular-nums}
.score th:first-child,.score td:first-child{text-align:left}
.wrap{overflow-x:auto}
.ok{color:#2fce7e;font-weight:600}.no{color:#ff7b7b;font-weight:600}
.stTabs [data-baseweb=tab]{font-size:1rem}
@media(max-width:1200px){[data-testid=stHorizontalBlock]{flex-wrap:wrap}[data-testid=stColumn]{min-width:100%}}
</style>""", unsafe_allow_html=True)


@st.cache_data
def base():
    px = data.load()
    return px, data.returns(px), data.events(px)


@st.cache_data
def saved_paths():
    kw = dict(index_col="date", parse_dates=True)
    return pd.read_csv(C.OUT / "garch_path.csv", **kw), pd.read_csv(C.OUT / "evt_path.csv", **kw)


@st.cache_data(show_spinner="Running the backtest")
def forecasts(level, window, lam):
    _, r, _ = base()
    g, e = saved_paths()
    f = models.rolling(r, level, window, lam)
    f["GARCH-t"] = models.garch_var(g, level)[0]
    f["EVT"] = models.evt_var(e, level)[0]
    return f.dropna()


@st.cache_data
def simulate(level, window, days, paths=20_000):
    _, r, _ = base()
    return models.monte_carlo_paths(r.iloc[-window:], models.frozen_uniforms(paths, days))


px, r, ev = base()
with st.sidebar:
    st.header("Position")
    position = st.number_input("Value in USD", 1_000, 100_000_000, C.POSITION, 10_000)
    level = st.select_slider("Confidence", [.90, .95, .975, .99, .995], .99, format_func=lambda v: f"{v:.1%}".replace(".0%", "%"))
    days = st.slider("Monte Carlo horizon, days", 1, 20, C.HORIZON)
    st.header("Models")
    window = st.select_slider("History window, days", [125, 250, 500], C.WINDOW)
    lam = st.slider("EWMA decay", .85, .99, C.LAMBDA, .01, help="Lower values forget the past faster")
    st.caption(f"Prices to {r.index[-1]:%d %B %Y}. Source: Yahoo Finance.")
    book = C.ROOT / "excel" / "Philips_VaR_Model.xlsx"
    if book.exists():
        st.download_button("Download the Excel model", book.read_bytes(), book.name, width="stretch")

g, e = saved_paths()
cur = models.current(r, level, window, lam, g, e)
fc = forecasts(level, window, lam)
bt = backtest.table(r, fc, level)
causes = drivers.breach_causes(px, fc["Historical"], level, window)
lab = f"{level:.1%}".replace(".0%", "%")
usd = lambda v: f"${v:,.0f}"

st.markdown(f"""<div class=hero><h1>Philips VaR Lab</h1>
<p>Can Value-at-Risk be trusted when the main danger is news, not everyday volatility? Koninklijke Philips, NYSE: PHG.</p></div>
<div class=kpis>
<div class=kpi><div class=l>Historical VaR, 1 day, {lab}</div><div class=v>{usd(cur.VaR['Historical'] * position)}</div><div class=n>{cur.VaR['Historical']:.1%} of the position</div></div>
<div class=kpi><div class=l>Expected Shortfall</div><div class=v>{usd(cur.ES['Historical'] * position)}</div><div class=n>average loss once VaR is broken</div></div>
<div class=kpi><div class=l>Breaches in the backtest</div><div class=v>{bt.Breaches['Historical']} vs {bt.Expected['Historical']:.0f}</div><div class=n>actual vs expected, {bt.Days['Historical']:,} days</div></div>
<div class=kpi><div class=l>Breaches on company days</div><div class=v>{(causes.cause == 'Company').sum()} of {len(causes)}</div><div class=n>S&P 500 not the cause</div></div>
<div class=kpi><div class=l>Worst breach</div><div class=v>{causes.multiple.max():.1f}x VaR</div><div class=n>{causes.multiple.idxmax():%d %B %Y}, {causes.loc[causes.multiple.idxmax(), 'return']:.1%}</div></div>
</div>""", unsafe_allow_html=True)

show = lambda fig: st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
t1, t2, t3, t4, t5, t6 = st.tabs(["Risk today", "Backtest", "Jumps", "Currency and market", "Stress lab", "Peers"])

with t1:
    v95 = forecasts(.95, window, lam)["Historical"]
    v99 = forecasts(.99, window, lam)["Historical"]
    show(ch.var_river(r, v95, v99, ev, title="VaR river: daily returns against the loss corridor"))
    a, b = st.columns(2)
    with a:
        show(ch.dumbbell(cur, position, title=f"Nine models, one day, {lab}"))
    with b:
        show(ch.probability_cloud(simulate(level, window, days), position, level,
                                  title=f"Probability cloud, {days} days"))
        st.caption("20,000 simulated paths with fat-tailed (Student-t) shocks.")
    show(ch.ridgeline(r, .99, title="How the shape of risk changed each year"))
    st.caption("Curve height is on a square-root scale so that rare moves stay visible.")

with t2:
    tick = lambda p: f"<span class=ok>✓ {p:.2f}</span>" if p >= .05 else f"<span class=no>✗ {p:.3f}</span>"
    rows = "".join(
        f"<tr><td>{m}</td><td>{q.Breaches:.0f}</td><td>{q.Expected:.0f}</td><td>{tick(q['Kupiec p'])}</td>"
        f"<td>{tick(q['Independence p'])}</td><td>{q['Average VaR']:.1%}</td><td>{q['Worst overshoot']:.1f}x</td></tr>"
        for m, q in bt.iterrows())
    st.markdown(f"<div class=wrap><table class=score><tr><th>Model, {lab}</th><th>Breaches</th><th>Expected</th><th>Kupiec: right number?</th>"
                f"<th>Christoffersen: no clusters?</th><th>Average VaR</th><th>Largest loss / VaR</th></tr>{rows}</table></div>", unsafe_allow_html=True)
    st.caption("✓ means the test does not reject the model at 5%. GARCH and EVT use an expanding window and ignore the window slider.")
    show(ch.breach_race(r, fc, level, ("Historical", "EWMA", "EVT"), title="Breach race: is the model inside its normal range?"))
    st.caption("Grey lines are the other models. A model that breaks far more often is left out of the chart and shown in the table.")
    show(ch.calendar(r, r.reindex(fc.index) < -fc["Historical"], title=f"Every trading day as a tile, {lab} historical VaR breaches framed"))

with t3:
    show(ch.jump_map(ev, title="What moved the share: 18 largest days"))
    a, b = st.columns([2, 3])
    with a:
        show(ch.concentration(drivers.jump_concentration(r), title="How few days create the risk"))
    with b:
        d = causes.sort_values("multiple", ascending=False).head(10).reset_index()
        d["event"] = d.date.map(ev.set_index("date").label).fillna("")
        st.markdown("**Ten worst VaR breaches**")
        st.dataframe(d[["date", "return", "multiple", "cause", "event"]], hide_index=True, width="stretch", column_config={
            "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
            "return": st.column_config.NumberColumn("Return", format="percent"),
            "multiple": st.column_config.ProgressColumn("Loss / VaR", format="%.1fx", min_value=0, max_value=6),
            "cause": "Cause", "event": "Event"})
    st.caption("Market day: the S&P 500 broke its own VaR that day, or beta explains at least half of the loss. Everything else is a company day.")
    with st.expander("All events with sources"):
        st.dataframe(ev[["date", "return", "market", "category", "label", "detail", "source"]], hide_index=True, width="stretch", column_config={
            "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
            "return": st.column_config.NumberColumn("PHG", format="percent"),
            "market": st.column_config.NumberColumn("S&P 500", format="percent"), "source": st.column_config.LinkColumn("Source")})

with t4:
    span = st.radio("Period", ["Full history", "Last two years"], horizontal=True)
    fx = drivers.fx_decomposition(px, None if span == "Full history" else 104)
    ms = drivers.market_split(px, None if span == "Full history" else 500, level)
    a, b = st.columns([3, 2])
    with a:
        show(ch.fx_waterfall(fx, title="What builds the annual volatility of PHG"))
    with b:
        st.metric("Risk that comes from EUR/USD", f"{fx['Share of risk']['EUR/USD']:.0%}")
        st.metric("Beta to the S&P 500", f"{ms['beta']:.2f}")
        st.metric("Variance explained by the market", f"{ms['r2']:.0%}")
        st.metric(f"{lab} VaR after hedging the market", usd(ms["var_hedged"] * position),
                  f"{ms['var_hedged'] / ms['var'] - 1:+.0%} vs unhedged", delta_color="inverse")
    st.caption("Currency split uses weekly returns: Amsterdam closes hours before New York, so daily figures mix two different days.")

with t5:
    a, b = st.columns(2)
    s = a.slider("Philips share in Amsterdam", -30, 30, -15, format="%d%%") / 100
    f = b.slider("EUR/USD", -12, 12, -3, format="%d%%") / 100
    show(ch.shock_grid(position, s, f, title="Shock map: move both risks at once"))
    show(ch.stress_lollipop(drivers.stress(px, ev), position, title="What past and imagined shocks would cost"))
    st.caption("Hypothetical shocks are the author's assumptions. Replays use actual PHG returns.")

with t6:
    names = {"PHG": "Philips", "GEHC": "GE HealthCare", "SHL": "Siemens Healthineers"}
    p = px[list(names) + ["SPX"]].dropna()
    show(ch.peer_rain(p[list(names)].pct_change().dropna().rename(columns=names), title=f"Same sector, different tails, since {p.index[0]:%B %Y}"))
    q = drivers.peers(px)
    st.dataframe(q, width="stretch", column_config={
        **{c: st.column_config.NumberColumn(format="percent") for c in q.columns[:5]},
        **{c: st.column_config.NumberColumn(format="%.2f") for c in q.columns[5:7]},
        "Days beyond 5%": st.column_config.NumberColumn(format="%d")})
    st.caption("Each share in its own currency. GE HealthCare has traded only since December 2022.")

st.divider()
st.caption("Educational project, not investment advice.")
