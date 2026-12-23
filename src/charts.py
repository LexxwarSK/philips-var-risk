"""Plotly figures shared by the dashboard, the README images and the workbook."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

DARK = dict(bg="#121a2b", ink="#e8edf6", muted="#93a1b8", grid="rgba(147,161,184,.16)",
            blue="#338ced", orange="#e76624", aqua="#00a888", red="#ff5c5c", grey="#5b6980",
            mid="#26324a")
LIGHT = dict(bg="#ffffff", ink="#191919", muted="#666666", grid="rgba(102,102,102,.18)",
             blue="#257de0", orange="#f47230", aqua="#00b894", red="#dc3c3d", grey="#9aa3b0",
             mid="#efefef")


def rgba(hex_, a):
    h = hex_.lstrip("#")
    return f"rgba({int(h[:2], 16)},{int(h[2:4], 16)},{int(h[4:], 16)},{a})"


def _style(fig, t, height=420, title=None, legend=True, **kw):
    fig.update_layout(
        height=height, paper_bgcolor=t["bg"], plot_bgcolor=t["bg"], showlegend=legend,
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color=t["muted"]),
        margin=dict(l=24, r=24, t=64 if title else 30, b=30),
        hoverlabel=dict(bgcolor=t["bg"], font=dict(color=t["ink"]), bordercolor=t["grey"]),
        legend=dict(orientation="h", y=1.0, yanchor="bottom", x=1, xanchor="right",
                    bgcolor="rgba(0,0,0,0)"), **kw)
    if title:
        fig.update_layout(title=dict(text=title, x=0.01, y=0.97, yanchor="top",
                                     font=dict(size=16, color=t["ink"])))
    ax = dict(gridcolor=t["grid"], zeroline=False, automargin=True, title_font_size=13)
    fig.update_xaxes(**ax)
    fig.update_yaxes(**ax)
    return fig


def var_river(r, v95, v99, events=None, t=DARK, title=None):
    """Loss corridor: the deeper the return falls through it, the rarer the day."""
    r = r.reindex(v99.index)
    f = go.Figure()
    f.add_scatter(x=v95.index, y=0 * v95, mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False)
    f.add_scatter(x=v95.index, y=-v95, fill="tonexty", name="Inside 95% VaR", mode="lines",
                  line=dict(width=0), fillcolor=rgba(t["blue"], .16),
                  hovertemplate="95%% VaR %{y:.1%}<extra></extra>".replace("%%", "%"))
    f.add_scatter(x=v99.index, y=-np.maximum(v99, v95), fill="tonexty", name="95% to 99% VaR", mode="lines",
                  line=dict(color=t["blue"], width=2), fillcolor=rgba(t["blue"], .42),
                  hovertemplate="99% VaR %{y:.1%}<extra></extra>")
    ok = r >= -v99
    f.add_scatter(x=r.index[ok], y=r[ok], mode="markers", name="Daily return",
                  marker=dict(size=3.5, color=t["muted"], opacity=.55),
                  hovertemplate="Return %{y:.1%}<extra></extra>")
    b = r[~ok]
    label = pd.Series("", index=b.index)
    if events is not None:
        ev = events.set_index("date")["label"]
        label = pd.Series(b.index.map(lambda d: ev.get(d, "")), index=b.index)
    f.add_scatter(x=b.index, y=b, mode="markers", name="99% breach",
                  marker=dict(size=11, color=t["red"], symbol="x", line=dict(width=1.5, color=t["bg"])),
                  customdata=np.c_[-b / v99[~ok], label],
                  hovertemplate="<b>%{y:.1%}</b>, %{customdata[0]:.1f}x VaR<br>%{customdata[1]}<extra></extra>")
    _style(f, t, 470, title, hovermode="x unified")
    f.update_yaxes(tickformat=".0%")
    return f


def ridgeline(r, level=.99, t=DARK, title=None):
    """One density per year with its own VaR mark."""
    f = go.Figure()
    grid = np.linspace(-.18, .28, 500)
    years = sorted(r.index.year.unique())
    for i, y in enumerate(years):
        x = r[r.index.year == y].to_numpy()
        base = len(years) - 1 - i
        # scale by the peak so shapes, not sample sizes, are compared
        d = stats.gaussian_kde(x, bw_method=.25)(grid)
        d = np.sqrt(d / d.max()) * 1.35      # square root keeps the tails visible
        f.add_scatter(x=grid, y=np.full(500, base), mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False)
        f.add_scatter(x=grid, y=base + d, fill="tonexty", mode="lines", showlegend=False,
                      line=dict(color=t["blue"], width=1.6), fillcolor=rgba(t["blue"], .30), hoverinfo="skip")
        q = np.quantile(x, 1 - level)
        f.add_scatter(x=[q], y=[base + .10], mode="markers", showlegend=i == 0,
                      name=f"{level:.0%} VaR of the year", marker=dict(symbol="line-ns", size=18, line=dict(color=t["orange"], width=3)),
                      hovertemplate=f"{y}: VaR {-q:.1%}<extra></extra>")
        far = x[np.abs(x) > .09]
        f.add_scatter(x=far, y=np.full(len(far), base + .10), mode="markers", showlegend=i == 0,
                      name="Move above 9%", marker=dict(size=9, color=t["red"], line=dict(width=1.5, color=t["bg"])),
                      hovertemplate=f"{y}: %{{x:.1%}}<extra></extra>")
    _style(f, t, 560, title)
    f.update_yaxes(tickvals=list(range(len(years))), ticktext=[str(y) for y in years[::-1]], showgrid=False)
    f.update_xaxes(tickformat=".0%", range=[-.18, .28])
    return f


def dumbbell(cur, position, t=DARK, title=None):
    """VaR on the left, average loss beyond it on the right."""
    d = cur.sort_values("ES")
    f = go.Figure()
    for m, row in d.iterrows():
        f.add_scatter(x=[row.VaR * position, row.ES * position], y=[m, m], mode="lines",
                      line=dict(color=t["grey"], width=3), hoverinfo="skip", showlegend=False)
    for col, name, color, sym in (("VaR", "VaR", t["blue"], "circle"), ("ES", "Expected Shortfall", t["orange"], "diamond")):
        f.add_scatter(x=d[col] * position, y=d.index, mode="markers+text", name=name,
                      marker=dict(size=14, color=color, symbol=sym, line=dict(width=2, color=t["bg"])),
                      text=[f"${v * position:,.0f}" for v in d[col]], textfont=dict(color=t["ink"], size=12),
                      textposition="middle left" if col == "VaR" else "middle right",
                      hovertemplate="%{y}: $%{x:,.0f}<extra>" + name + "</extra>")
    _style(f, t, 90 + 42 * len(d), title)
    pad = (d.ES.max() - d.VaR.min()) * position * .22
    f.update_xaxes(tickformat="$,.0f",
                   range=[d.VaR.min() * position - pad, d.ES.max() * position + pad])
    f.update_yaxes(showgrid=False)
    return f


def breach_race(r, fc, level, highlight, t=DARK, title=None):
    """Cumulative breaches against the range a correct model would stay in."""
    n = np.arange(1, len(fc) + 1)
    lo, hi = stats.binom.ppf(.05, n, 1 - level), stats.binom.ppf(.95, n, 1 - level)
    f = go.Figure()
    f.add_scatter(x=fc.index, y=lo, mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False)
    f.add_scatter(x=fc.index, y=hi, fill="tonexty", line=dict(width=0), mode="lines",
                  name="Normal range for a correct model (90%)", fillcolor=rgba(t["muted"], .22), hoverinfo="skip")
    colors = dict(zip(highlight, (t["blue"], t["orange"], t["aqua"])))
    order = [m for m in fc if m not in colors] + list(highlight)
    for m in order:
        cum = (r.reindex(fc.index) < -fc[m]).cumsum()
        if m not in colors and cum.iloc[-1] > 2.2 * hi[-1]:
            continue                        # off the scale, reported in the table instead
        on = m in colors
        f.add_scatter(x=fc.index, y=cum, name=m, mode="lines", showlegend=on,
                      line=dict(color=colors.get(m, t["grey"]), width=2.6 if on else 1, shape="hv"),
                      opacity=1 if on else .6, hovertemplate="%{y:.0f}<extra>" + m + "</extra>")
    _style(f, t, 430, title, hovermode="x unified")
    f.update_yaxes(title="Breaches so far")
    return f


def calendar(r, hits, t=DARK, title=None, cap=.06):
    """Every trading day since 2021 as one tile. Rings are VaR breaches."""
    n = pd.Series(hits.index.year).value_counts()
    years = sorted(n[n > 20].index)
    hits = hits[hits.index.year.isin(years)]
    z = np.full((len(years) * 6, 54), np.nan)
    txt = np.full(z.shape, "", dtype=object)
    rx, ry = [], []
    for d, v in r.reindex(hits.index).items():
        row = years.index(d.year) * 6 + d.weekday()
        col = (d.dayofyear - 1 + pd.Timestamp(d.year, 1, 1).weekday()) // 7
        z[row, col], txt[row, col] = v, f"{d:%a %d %b %Y}<br>{v:+.1%}"
        if hits[d]:
            rx.append(col); ry.append(row)
    f = go.Figure(go.Heatmap(z=z, text=txt, hovertemplate="%{text}<extra></extra>", xgap=2, ygap=2,
                             zmin=-cap, zmax=cap, colorscale=[[0, t["orange"]], [.5, t["mid"]], [1, t["blue"]]],
                             colorbar=dict(tickformat="+.0%", thickness=10, outlinewidth=0, len=.6,
                                           tickvals=[-cap, 0, cap])))
    f.add_scatter(x=rx, y=ry, mode="markers", name="VaR breach", hoverinfo="skip",
                  marker=dict(symbol="square-open", size=14, color=t["ink"], line=dict(width=2.2)))
    _style(f, t, 104 * len(years) + 70, title)
    f.update_yaxes(autorange="reversed", tickvals=[i * 6 + 2 for i in range(len(years))],
                   ticktext=[str(y) for y in years], showgrid=False)
    mids = [pd.Timestamp(2023, m, 15).dayofyear // 7 for m in range(1, 13)]
    f.update_xaxes(tickvals=mids, ticktext=list("JFMAMJJASOND"), showgrid=False)
    return f


def jump_map(ev, t=DARK, title=None):
    f = go.Figure()
    for cat, color in (("Company", t["blue"]), ("Market", t["orange"])):
        e = ev[ev.category == cat]
        f.add_scatter(x=e.date, y=e["return"], mode="markers", name=f"{cat} news",
                      marker=dict(size=e["return"].abs() * 230 + 6, sizemode="diameter", color=rgba(color, .72),
                                  line=dict(width=2, color=t["bg"])),
                      customdata=np.c_[e.label, e.detail, e.market],
                      hovertemplate="<b>%{customdata[0]}</b><br>%{x|%d %b %Y}: %{y:+.1%}<br>%{customdata[1]}"
                                    "<br>S&P 500 that day: %{customdata[2]:+.1%}<extra></extra>")
    show = {"China sales warning": (-70, 26), "Profit warning and wider recall": (0, 36), "EUR 1.3bn write-down": (75, 26),
            "Recall lawsuits settled": (0, -44), "Orders return to growth": (10, -30), "Q1 beat, legal provision": (-10, -32),
            "Margin outlook beats": (-10, -28), "Weak 2025 outlook, China": (95, 22), "COVID crash": (30, 30),
            "US inflation relief rally": (-70, -24)}
    seen = set()
    for e in ev.sort_values("return").itertuples():
        if e.label in show and e.label not in seen:
            seen.add(e.label)
            ax, ay = show[e.label]
            f.add_annotation(x=e.date, y=ev.loc[e.Index, "return"], text=e.label, ax=ax, ay=ay, showarrow=True,
                             arrowwidth=1, arrowcolor=t["grey"], arrowhead=0, font=dict(size=12, color=t["ink"]))
    f.add_hline(y=0, line=dict(color=t["grey"], width=1))
    _style(f, t, 520, title)
    f.update_yaxes(tickformat="+.0%", range=[-.23, .36])
    f.update_xaxes(range=["2019-10-01", "2027-04-30"])
    return f


def concentration(jc, t=DARK, title=None):
    d = jc.head(100)
    f = go.Figure(go.Scatter(x=d.days, y=d.share, mode="lines", fill="tozeroy", line=dict(color=t["blue"], width=2.5),
                             fillcolor=rgba(t["blue"], .22), hovertemplate="%{x} largest days: %{y:.0%}<extra></extra>"))
    p = d[d.days == 10].iloc[0]
    f.add_scatter(x=[10], y=[p.share], mode="markers", marker=dict(size=12, color=t["orange"], line=dict(width=2, color=t["bg"])), hoverinfo="skip")
    f.add_annotation(x=10, y=p.share, text=f"10 days = {p.share:.0%} of all variance", ax=95, ay=26,
                     arrowcolor=t["grey"], arrowhead=0, font=dict(color=t["ink"]))
    _style(f, t, 360, title, legend=False)
    f.update_yaxes(tickformat=".0%", rangemode="tozero")
    f.update_xaxes(title="Number of largest days")
    return f


def fx_waterfall(fx, t=DARK, title=None):
    v = fx["Vol contribution"]
    f = go.Figure(go.Waterfall(
        x=["Philips share<br>(in euro)", "EUR/USD", "Closing-time<br>gap", "PHG in dollars"],
        y=[*v, v.sum()], measure=["relative"] * 3 + ["total"],
        text=[f"{x:.1%}" for x in [*v, v.sum()]], textposition="outside", textfont=dict(color=t["ink"]),
        connector=dict(line=dict(color=t["grey"], width=1)), increasing=dict(marker_color=t["blue"]),
        decreasing=dict(marker_color=t["orange"]), totals=dict(marker_color=t["aqua"]), width=.55,
        hovertemplate="%{x}: %{y:.1%}<extra></extra>"))
    _style(f, t, 400, title, legend=False)
    f.update_yaxes(tickformat=".0%", range=[0, v.sum() * 1.15])
    return f


def shock_grid(position, share, fx, t=DARK, title=None):
    a, b = np.linspace(-.30, .30, 61), np.linspace(-.12, .12, 49)
    z = ((1 + a[None, :]) * (1 + b[:, None]) - 1) * position
    m = np.abs(z).max()
    f = go.Figure(go.Contour(x=a, y=b, z=z, zmin=-m, zmax=m, ncontours=17,
                             colorscale=[[0, t["orange"]], [.5, t["mid"]], [1, t["blue"]]],
                             line=dict(width=.6, color=t["bg"]), contours=dict(showlabels=True, labelformat="$,.0f",
                             labelfont=dict(size=11, color=t["ink"])), showscale=False,
                             hovertemplate="Share %{x:+.0%}, EUR/USD %{y:+.1%}<br>P&L $%{z:,.0f}<extra></extra>"))
    pnl = ((1 + share) * (1 + fx) - 1) * position
    f.add_scatter(x=[share], y=[fx], mode="markers+text", text=[f"<b>{'-' if pnl < 0 else '+'}${abs(pnl):,.0f}</b>"], textposition="top center",
                  textfont=dict(color=t["ink"], size=16), marker=dict(size=17, color=t["ink"], symbol="circle-open", line=dict(width=4)), hoverinfo="skip")
    _style(f, t, 430, title, legend=False)
    f.update_xaxes(title="Philips share in Amsterdam", tickformat="+.0%")
    f.update_yaxes(title="EUR/USD", tickformat="+.0%")
    return f


def stress_lollipop(s, position, t=DARK, title=None):
    d = s.sort_values("Move", ascending=False)
    f = go.Figure()
    for typ, color in (("Hypothetical", t["blue"]), ("Period replay", t["orange"]), ("One-day replay", t["aqua"])):
        e = d[d.Type == typ]
        xs, ys = [], []
        for _, q in e.iterrows():
            xs += [0, q.Move * position, None]; ys += [q.Scenario, q.Scenario, None]
        f.add_scatter(x=xs, y=ys, mode="lines", line=dict(color=color, width=2.5), hoverinfo="skip", showlegend=False)
        f.add_scatter(x=e.Move * position, y=e.Scenario, mode="markers+text", name=typ, customdata=e.Detail,
                      marker=dict(size=13, color=color, line=dict(width=2, color=t["bg"])),
                      text=[f"-${-m * position:,.0f}" for m in e.Move], textposition="middle left", textfont=dict(color=t["ink"]),
                      hovertemplate="%{y}<br>%{customdata}<extra></extra>")
    _style(f, t, 80 + 34 * len(d), title)
    f.update_yaxes(categoryorder="array", categoryarray=list(d.Scenario[::-1]), showgrid=False)
    f.update_xaxes(tickformat="$,.0f", range=[d.Move.min() * position * 1.18, 0])
    return f


def probability_cloud(paths, position, level, t=DARK, title=None):
    """Nested quantile bands of simulated P&L."""
    days = np.arange(paths.shape[1] + 1)
    p = np.c_[np.zeros(len(paths)), paths] * position
    f = go.Figure()
    for lo, hi, a in ((.01, .99, .12), (.05, .95, .16), (.15, .85, .22), (.30, .70, .30)):
        f.add_scatter(x=days, y=np.quantile(p, lo, 0), mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False)
        f.add_scatter(x=days, y=np.quantile(p, hi, 0), fill="tonexty", line=dict(width=0), mode="lines",
                      fillcolor=rgba(t["blue"], a), name=f"{hi - lo:.0%} of paths", hoverinfo="skip")
    f.add_scatter(x=days, y=np.median(p, 0), mode="lines", line=dict(color=t["ink"], width=2), name="Median",
                  hovertemplate="Day %{x}: $%{y:,.0f}<extra>Median</extra>")
    q = np.quantile(p, 1 - level, 0)
    f.add_scatter(x=days, y=q, mode="lines+markers", line=dict(color=t["orange"], width=2.5), marker=dict(size=8),
                  name=f"{level:.1%} VaR".replace(".0%", "%"), hovertemplate="Day %{x}: $%{y:,.0f}<extra>VaR</extra>")
    _style(f, t, 468, title)
    f.update_layout(legend=dict(y=-.2, yanchor="top", x=0, xanchor="left"))
    f.update_xaxes(title="Trading days from now", dtick=1 if len(days) < 13 else 2)
    f.update_yaxes(tickformat="$,.0f")
    return f


def peer_rain(returns, t=DARK, title=None):
    """Half violin plus every single day underneath."""
    f = go.Figure()
    rng = np.random.default_rng(1)
    for i, (name, color) in enumerate(zip(returns, (t["blue"], t["orange"], t["aqua"]))):
        x = returns[name].dropna()
        base = 2 - i
        g = np.linspace(-.17, .28, 500)
        d = stats.gaussian_kde(x, .2)(g)
        f.add_scatter(x=g, y=np.full(500, base), mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False)
        f.add_scatter(x=g, y=base + np.sqrt(d / d.max()) * .55, fill="tonexty", line=dict(color=color, width=1.6), mode="lines",
                      fillcolor=rgba(color, .3), hoverinfo="skip", showlegend=False)
        f.add_scatter(x=x, y=base - .16 + rng.uniform(-.09, .09, len(x)), mode="markers", showlegend=False,
                      marker=dict(size=5, color=color, opacity=.45), customdata=x.index.strftime("%d %b %Y"),
                      hovertemplate=name + ", %{customdata}: %{x:.1%}<extra></extra>")
        q = np.quantile(x, .01)
        f.add_scatter(x=[q, q], y=[base - .28, base + .3], mode="lines", line=dict(color=t["ink"], width=2),
                      name="99% VaR", showlegend=i == 0, hovertemplate=f"VaR {-q:.1%}<extra></extra>")
        f.add_annotation(x=q, y=base + .36, text=f"{-q:.1%}", showarrow=False, font=dict(color=t["ink"]))
    _style(f, t, 520, title)
    f.update_yaxes(tickvals=[2, 1, 0], ticktext=list(returns), showgrid=False)
    f.update_xaxes(tickformat=".0%", range=[-.18, .28])
    return f
