"""Build the workbook: Python writes the layout, Excel does the maths.

Every VaR number is a live formula. Only GARCH, EVT parameters and the pictures
come ready-made from Python, because Excel cannot estimate them.
Usage: python excel/build_excel.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name as L

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as C  # noqa: E402
from src import charts as ch, data, drivers, models  # noqa: E402

OUT = C.ROOT / "excel" / "Philips_VaR_Model.xlsx"
NAVY, PANEL, INK, MUTED, LINE = "#0B1F3F", "#F3F6FB", "#191919", "#666666", "#D9E0EA"
BLUE, PALE, ORANGE, AQUA, RED = "#257DE0", "#CCE3FD", "#F47230", "#00B894", "#DC3C3D"
LEVELS = [.90, .95, .975, .99, .995]
SHEETS = ["Dashboard", "Models", "Backtest", "Jumps", "Currency", "Stress", "Peers", "Python Lab", "Python Code"]
MODELS = ["Historical", "Normal", "Student-t", "Cornish-Fisher", "EWMA", "Filtered historical", "GARCH-t", "EVT"]


class Book:
    def __init__(self):
        self.wb = xlsxwriter.Workbook(OUT, {"default_date_format": "dd mmm yyyy"})
        self.cache = {}

    def f(self, **k):
        k = {"font_name": "Arial", "font_size": 10, "font_color": INK, "valign": "vcenter", **k}
        key = tuple(sorted(k.items()))
        if key not in self.cache:
            self.cache[key] = self.wb.add_format(k)
        return self.cache[key]

    def sheet(self, name, title, sub, cols, last):
        """Visible sheet with a banner and a navigation row."""
        ws = self.wb.add_worksheet(name)
        ws.hide_gridlines(2)
        ws.set_tab_color(BLUE)
        ws.set_column(0, 0, 2.2)
        for i, w in enumerate(cols):
            ws.set_column(i + 1, i + 1, w)
        band = self.f(bg_color=NAVY)
        for r, h in ((0, 9), (1, 30), (2, 19), (3, 9)):
            ws.set_row(r, h, None)
            for c in range(last + 1):
                ws.write_blank(r, c, None, band)
        ws.write(1, 1, title, self.f(bg_color=NAVY, font_color="#FFFFFF", font_size=20, bold=True))
        ws.write(2, 1, sub, self.f(bg_color=NAVY, font_color="#B6D5F8"))
        ws.set_landscape(); ws.fit_to_pages(1, 0); ws.set_paper(9)
        return ws

    def head(self, ws, r, c, names, first_left=True):
        ws.set_row(r, 30)
        for i, n in enumerate(names):
            ws.write(r, c + i, n, self.f(bold=True, font_color="#FFFFFF", bg_color=BLUE, text_wrap=True,
                                         align="left" if i == 0 and first_left else "center"))

    def h2(self, ws, r, c, text):
        ws.set_row(r, 24)
        ws.write(r, c, text, self.f(bold=True, font_size=13, font_color=NAVY))


def chart_base(c, title, w, h, legend="bottom"):
    c.set_title({"name": title, "overlay": False, "layout": {"x": .015, "y": .02},
                 "name_font": {"name": "Arial", "size": 12, "bold": True, "color": NAVY}})
    c.set_size({"width": w, "height": h})
    c.set_chartarea({"border": {"color": LINE}, "fill": {"color": "#FFFFFF"}})
    c.set_plotarea({"fill": {"none": True}})
    c.set_legend({"none": True} if not legend else {"position": legend, "font": {"name": "Arial", "size": 9, "color": MUTED}})


AX = {"num_font": {"name": "Arial", "size": 9, "color": MUTED}, "line": {"color": LINE},
      "major_gridlines": {"visible": True, "line": {"color": "#E9EDF3", "width": .75}},
      "name_font": {"name": "Arial", "size": 9, "bold": False, "color": MUTED}}


def build():
    px = data.load()
    r = data.returns(px)
    ev = data.events(px)
    kw = dict(index_col="date", parse_dates=True)
    garch = pd.read_csv(C.OUT / "garch_path.csv", **kw)
    evt = pd.read_csv(C.OUT / "evt_path.csv", **kw)
    B = Book(); wb, f = B.wb, B.f

    N = len(r)                      # number of returns
    E0 = 5                          # first Engine row (0-based): return no. 1
    first, last, nxt = E0 + 1, E0 + N, E0 + N + 1   # 1-based Excel rows
    pct = f(num_format="0.0%", align="center"); pct2 = f(num_format="0.00%", align="center")
    usd = f(num_format='$#,##0;-$#,##0;"-"', align="center"); num = f(num_format="0", align="center")
    dec = f(num_format="0.00", align="center"); txt = f(); note = f(font_color=MUTED, font_size=9)
    wrap = f(font_color=MUTED, font_size=9, text_wrap=True, valign="top")
    inp = dict(bg_color="#FFF9C4", font_color="#0000FF", bold=True, align="center", border=1, border_color="#E0C95A")

    ws = {}
    # ------------------------------------------------ Dashboard shell (narrow grid)
    G = 60
    d = ws["Dashboard"] = B.sheet("Dashboard", "Philips VaR Model", "Koninklijke Philips N.V., NYSE: PHG. Can VaR be trusted when the main danger is news?", [2.35] * G, G + 1)
    # ------------------------------------------------ other sheets, created in tab order
    ws["Models"] = B.sheet("Models", "Nine ways to measure one risk", "Forecast for the next trading day. All cells follow the inputs on the Dashboard.", [22, 13, 13, 14, 14, 14, 62], 8)
    ws["Backtest"] = B.sheet("Backtest", "Did the models keep their promise?", "Each day is forecast with earlier data only, then compared with the real return.", [21] + [11.5] * 13, 14)
    ws["Jumps"] = B.sheet("Jumps", "The 18 days that shaped the risk", "Largest daily moves since 2020 and what caused them.", [13, 11, 24, 11, 12, 31, 54, 13], 9)
    ws["Currency"] = B.sheet("Currency", "How much of the risk is the dollar?", "PHG trades in dollars, the main share in euro. Weekly returns, Wednesday to Wednesday.", [26, 15, 15, 17, 3, 26, 15, 15, 12], 9)
    ws["Stress"] = B.sheet("Stress", "What would a shock cost?", "Yellow cells are assumptions. Change them and the losses update.", [32, 14, 13, 13, 15, 24, 3] + [10.5] * 8, 15)
    ws["Peers"] = B.sheet("Peers", "Same sector, different tails", "Philips, GE HealthCare and Siemens Healthineers on the same dates, each in its own currency.", [24, 17, 17, 20, 3, 12, 12, 12, 12, 12, 12, 12], 13)
    ws["Python Lab"] = B.sheet("Python Lab", "What Python adds", "Charts and models Excel cannot build on its own, plus a check that both tools agree.", [24, 13, 13, 13, 16, 3, 12, 12, 12, 12, 12, 12], 15)
    ws["Python Code"] = B.sheet("Python Code", "The code behind the model", "Taken from src/models.py in the repository each time the workbook is built.", [5, 118], 3)

    for name in SHEETS:
        w = ws[name]
        w.set_row(4, 22)
        step = 6 if name == "Dashboard" else 1
        if name == "Dashboard":
            for i, s in enumerate(SHEETS[1:]):
                a = 1 + i * step + i
                w.merge_range(4, a, 4, a + step - 1, "", f())
                w.write_url(4, a, f"internal:'{s}'!A1", f(font_color=BLUE, underline=0, bold=True, align="left"), s)
        else:
            w.write_url(4, 1, "internal:'Dashboard'!A1", f(font_color=BLUE, underline=0, bold=True), "< Dashboard")

    eng = wb.add_worksheet("Engine"); mc = wb.add_worksheet("MonteCarlo")
    wk = wb.add_worksheet("Weekly"); pe = wb.add_worksheet("PeerData"); dt = wb.add_worksheet("Data")
    for w in (eng, mc, wk, pe, dt):
        w.set_tab_color("#9AA3B0"); w.hide_gridlines(2)

    # ------------------------------------------------ Dashboard inputs
    lab = f(font_color=MUTED, font_size=9)
    d.set_row(5, 6)
    inputs = [("Position, USD", C.POSITION, "$#,##0"), ("Confidence", .99, "0.0%"),
              ("Window, days", C.WINDOW, "0"), ("EWMA decay", C.LAMBDA, "0.00")]
    d.set_row(6, 18); d.set_row(7, 22)
    names = ["Position", "Confidence", "Window", "Lambda"]
    for i, (l, v, nf) in enumerate(inputs):
        a = 1 + i * 10
        d.merge_range(6, a, 6, a + 8, l, lab)
        d.merge_range(7, a, 7, a + 8, v, f(num_format=nf, **inp))
        wb.define_name(names[i], f"=Dashboard!${L(a)}$8")
    d.merge_range(6, 41, 7, 60, "Yellow cells are yours to change. Everything else recalculates.", f(font_color=MUTED, font_size=9, text_wrap=True))
    d.data_validation(7, 11, 7, 11, {"validate": "list", "source": LEVELS})
    d.data_validation(7, 21, 7, 21, {"validate": "list", "source": [125, 250, 500]})
    d.data_validation(7, 31, 7, 31, {"validate": "decimal", "criteria": "between", "minimum": .8, "maximum": .995})
    d.data_validation(7, 1, 7, 1, {"validate": "decimal", "criteria": ">", "value": 0})

    # ------------------------------------------------ Data
    dt.set_column(0, 0, 13); dt.set_column(1, 8, 12)
    dt.write(0, 0, "Daily prices adjusted for dividends. Source: Yahoo Finance. PHG also corrected for the 2020, 2023 and 2024 dividends paid in shares.", f(bold=True))
    dt.write(1, 0, "PHG in USD, PHIA and SHL in EUR. New York trading days.", note)
    cols = ["PHG", "PHIA", "EURUSD", "SPX", "SXXP", "GEHC", "SHL"]
    B.head(dt, 3, 0, ["Date"] + cols)
    for i, (day, row) in enumerate(px[cols].iterrows()):
        dt.write_datetime(4 + i, 0, day, f(num_format="dd mmm yyyy", align="left"))
        for j, c in enumerate(cols):
            if pd.notna(row[c]):
                dt.write_number(4 + i, 1 + j, row[c], f(num_format="0.0000" if c == "EURUSD" else "#,##0.00", font_color="#0000FF"))
    dt.freeze_panes(4, 1)

    # ------------------------------------------------ Engine
    H = ["Date", "No.", "PHG return", "EWMA variance", "Shock / vol", *[f"VaR {m}" for m in MODELS],
         *[f"Hit {m}" for m in MODELS], "Year", "S&P 500 return", "Beta", "S&P 500 VaR", "Market day",
         "Hit no.", "Loss / VaR", "Cum. Historical", "Cum. EWMA", "Cum. EVT", "Range low", "Range high", "Skew", "Kurtosis", "t df",
         *[f"GARCH {l:.1%}" for l in LEVELS], "EVT u", "EVT xi", "EVT beta", "EVT share", "Test day", "Minus VaR"]
    ix = {h: i for i, h in enumerate(H)}
    c_ = {h: L(i) for h, i in ix.items()}
    eng.set_column(0, 0, 13); eng.set_column(1, len(H), 11.5)
    eng.write(0, 0, "Calculation sheet: one row per trading day, the last row is tomorrow's forecast.", f(bold=True))
    eng.write(1, 0, "GARCH and EVT columns are values estimated in Python. All other columns are formulas.", note)
    B.head(eng, 4, 0, H)
    eng.freeze_panes(5, 1)
    R = f"${c_['PHG return']}${first}:${c_['PHG return']}${last}"
    SR = f"${c_['S&P 500 return']}${first}:${c_['S&P 500 return']}${last}"
    SH = f"${c_['Shock / vol']}${first}:${c_['Shock / vol']}${last}"
    p4 = f(num_format="0.00%", align="center"); gen = f(num_format="0.0000", align="center"); it = f(num_format="0", align="center")
    val = f(num_format="0.00%", align="center", font_color="#0000FF"); valn = f(num_format="0.0000", align="center", font_color="#0000FF")
    gv = {l: models.garch_var(garch, l)[0].to_numpy() for l in LEVELS}
    z = "NORMSINV(1-Confidence)"
    for i in range(N + 1):
        x = E0 + i + 1               # Excel row number
        row = E0 + i
        n = i + 1
        fc = i == N
        if fc:
            eng.write(row, 0, "Next day", f(bold=True))
        else:
            eng.write_formula(row, 0, f"=Data!A{x}", f(num_format="dd mmm yyyy", align="left"))
        eng.write_number(row, 1, n, it)
        w = lambda h, s, fm=p4: eng.write_formula(row, ix[h], "=" + s, fm)
        ret = f"{c_['PHG return']}{x}"
        if not fc:
            w("PHG return", f"Data!B{x}/Data!B{x - 1}-1")
            w("S&P 500 return", f"Data!E{x}/Data!E{x - 1}-1")
            w("Year", f"YEAR(A{x})", it)
        if i == 0:
            w("EWMA variance", f"VAR({c_['PHG return']}{first}:INDEX({R},Window))", f(num_format="0.000000", align="center"))
        else:
            w("EWMA variance", f"Lambda*{c_['EWMA variance']}{x - 1}+(1-Lambda)*{c_['PHG return']}{x - 1}^2", f(num_format="0.000000", align="center"))
        if not fc:
            w("Shock / vol", f"{ret}/SQRT({c_['EWMA variance']}{x})", dec)
        if n > min(125, C.WINDOW):
            ok = f"$B{x}<=Window"
            rng = f"INDEX({R},$B{x}-Window):{c_['PHG return']}{x - 1}"
            srg = f"INDEX({SR},$B{x}-Window):{c_['S&P 500 return']}{x - 1}"
            shg = f"INDEX({SH},$B{x}-Window):{c_['Shock / vol']}{x - 1}"
            g = lambda h, s, fm=p4: w(h, f'IF({ok},"",{s})', fm)
            S, K, V = (f"{c_[h]}{x}" for h in ("Skew", "Kurtosis", "t df"))
            g("Skew", f"SKEW({rng})", dec); g("Kurtosis", f"KURT({rng})", dec)
            g("t df", f"IF({K}>0,MAX(5,MIN(100,ROUND(4+6/{K},0))),100)", it)
            g("VaR Historical", f"-PERCENTILE({rng},1-Confidence)")
            g("VaR Normal", f"-(AVERAGE({rng})+{z}*STDEV({rng}))")
            g("VaR Student-t", f"-(AVERAGE({rng})-TINV(2*(1-Confidence),{V})*SQRT(({V}-2)/{V})*STDEV({rng}))")
            g("VaR Cornish-Fisher", f"-(AVERAGE({rng})+({z}+({z}^2-1)*{S}/6+({z}^3-3*{z})*{K}/24-(2*{z}^3-5*{z})*{S}^2/36)*STDEV({rng}))")
            g("VaR EWMA", f"-{z}*SQRT({c_['EWMA variance']}{x})")
            g("VaR Filtered historical", f"-PERCENTILE({shg},1-Confidence)*SQRT({c_['EWMA variance']}{x})")
            j = i - C.WINDOW
            if j >= 0:
                for l in LEVELS:
                    eng.write_number(row, ix[f"GARCH {l:.1%}"], gv[l][j], val)
                for h, k in (("EVT u", "u"), ("EVT xi", "xi"), ("EVT beta", "beta"), ("EVT share", "share")):
                    eng.write_number(row, ix[h], evt[k].iloc[j], valn)
                ga, gb = c_[f"GARCH {LEVELS[0]:.1%}"], c_[f"GARCH {LEVELS[-1]:.1%}"]
                g("VaR GARCH-t", f"INDEX({ga}{x}:{gb}{x},MATCH(Confidence,Models!$C$24:$G$24,0))")
                u, xi, be, sh = (f"{c_[h]}{x}" for h in ("EVT u", "EVT xi", "EVT beta", "EVT share"))
                g("VaR EVT", f"{u}+{be}/{xi}*(((1-Confidence)/{sh})^(-{xi})-1)")
            if not fc:
                # every model is tested on the same days: at least 250 earlier returns
                T = f"{c_['Test day']}{x}"
                w("Test day", f"IF($B{x}>MAX(Window,{C.WINDOW}),1,0)", it)
                for m in MODELS:
                    v = f"{c_['VaR ' + m]}{x}"
                    w(f"Hit {m}", f'IF({T}=0,"",IF({ret}<-{v},1,0))', it)
                t = lambda h, s, fm=p4: w(h, f'IF({T}=0,"",{s})', fm)
                sp = f"{c_['S&P 500 return']}{x}"
                hh, vh = f"{c_['Hit Historical']}{x}", f"{c_['VaR Historical']}{x}"
                w("Minus VaR", f"IF({T}=0,0,-{vh})")
                t("Beta", f"SLOPE({rng},{srg})", dec)
                t("S&P 500 VaR", f"-PERCENTILE({srg},1-Confidence)")
                t("Market day", f"IF(OR({sp}<-{c_['S&P 500 VaR']}{x},{c_['Beta']}{x}*{sp}/MIN({ret},-0.000001)>=0.5),1,0)", it)
                rk = lambda h: f"SUM({c_[h]}${first + 125}:{c_[h]}{x})"
                t("Hit no.", f"IF({hh}=1,{rk('Hit Historical')},\"\")", it)
                t("Loss / VaR", f"IF({hh}=1,-{ret}/{vh},\"\")", dec)
                t("Cum. Historical", rk("Hit Historical"), it); t("Cum. EWMA", rk("Hit EWMA"), it); t("Cum. EVT", rk("Hit EVT"), it)
                k = f"SUM({c_['Test day']}${first + 125}:{c_['Test day']}{x})"
                t("Range low", f"CRITBINOM({k},1-Confidence,0.05)", it)
                t("Range high", f"CRITBINOM({k},1-Confidence,0.95)", it)
    fr = first + 125                                   # first row that can hold a hit
    col = lambda h: f"Engine!${c_[h]}${fr}:${c_[h]}${last}"
    nx = lambda h: f"Engine!${c_[h]}${nxt}"
    # window of returns used for tomorrow
    WR = f"INDEX(Engine!{R},{N}-Window+1):Engine!${c_['PHG return']}${last}"
    WS = f"INDEX(Engine!{SH},{N}-Window+1):Engine!${c_['Shock / vol']}${last}"

    # ------------------------------------------------ Monte Carlo
    U = models.frozen_uniforms()
    mc.write(0, 0, "Monte Carlo: 2,000 paths of 10 days with Student-t shocks. Blue numbers are frozen random draws shared with Python.", f(bold=True))
    mc.write(2, 0, "Mean", txt); mc.write_formula(2, 1, f"=AVERAGE({WR})", f(num_format="0.0000%"))
    mc.write(2, 2, "Scale", txt); mc.write_formula(2, 3, f"=STDEV({WR})*SQRT((F3-2)/F3)", f(num_format="0.0000%"))
    mc.write(2, 4, "t df", txt); mc.write_formula(2, 5, f"={nx('t df')}", it)
    B.head(mc, 4, 0, [f"Draw {i}" for i in range(1, 11)] + [f"Day {i}" for i in range(1, 11)] + ["Day 1 return", "Day 10 return"])
    mc.freeze_panes(5, 0); mc.set_column(0, 21, 10)
    fu = f(num_format="0.0000", font_color="#0000FF", align="center")
    for i in range(len(U)):
        x = 6 + i
        for j in range(10):
            mc.write_number(5 + i, j, U[i, j], fu)
            a = f"{L(j)}{x}"
            mc.write_formula(5 + i, 10 + j, f"=1+$B$3+$D$3*IF({a}<0.5,-TINV(2*{a},$F$3),TINV(2*(1-{a}),$F$3))", gen)
        mc.write_formula(5 + i, 20, f"=K{x}-1", p4)
        mc.write_formula(5 + i, 21, f"=PRODUCT(K{x}:T{x})-1", p4)
    M1, M10 = f"MonteCarlo!$U$6:$U${5 + len(U)}", f"MonteCarlo!$V$6:$V${5 + len(U)}"

    # ------------------------------------------------ Models
    w = ws["Models"]
    B.h2(w, 5, 1, "Loss that should not be exceeded")
    B.head(w, 6, 1, ["Model", "VaR, 1 day", "Expected Shortfall", "VaR, USD", "Shortfall, USD", "VaR 10 days, USD", "What it assumes"])
    tail = "(1-Confidence)"
    tes = lambda rg, v: f"-SUMPRODUCT(({rg}<=-{v}+1E-12)*{rg})/SUMPRODUCT(--({rg}<=-{v}+1E-12))"
    V, S, K = nx("t df"), nx("Skew"), nx("Kurtosis")
    q = f"(-TINV(2*{tail},{V}))"
    tp = f"EXP(GAMMALN(({V}+1)/2)-GAMMALN({V}/2))/SQRT({V}*PI())*(1+{q}^2/{V})^(-({V}+1)/2)"
    phi = f"(NORMDIST({z},0,1,FALSE)/{tail})"
    cf = f"(-{phi}+(-{z}*{phi})*{S}/6+(-({z}^2+2)*{phi}+3*{phi})*{K}/24-(-2*({z}^2+2)*{phi}+5*{phi})*{S}^2/36)"
    sg = f"SQRT({nx('EWMA variance')})"
    last_g = garch.iloc[-1]
    ges = [models.garch_var(garch.iloc[[-1]], l)[1].iloc[0] for l in LEVELS]
    rows = [
        ("Historical", nx("VaR Historical"), tes(WR, "C8"), "Tomorrow looks like the days in the window"),
        ("Normal", nx("VaR Normal"), f"-(AVERAGE({WR})-STDEV({WR})*{phi})", "Returns follow a bell curve"),
        ("Student-t", nx("VaR Student-t"), f"-(AVERAGE({WR})-STDEV({WR})*SQRT(({V}-2)/{V})*{tp}/{tail}*({V}+{q}^2)/({V}-1))", "Bell curve with fatter tails"),
        ("Cornish-Fisher", nx("VaR Cornish-Fisher"), f"-(AVERAGE({WR})+{cf}*STDEV({WR}))", "Bell curve bent by skew and kurtosis; breaks when kurtosis is extreme"),
        ("Monte Carlo", f"-PERCENTILE({M1},{tail})", tes(M1, "C12"), "2,000 simulated paths, Student-t shocks"),
        ("EWMA", nx("VaR EWMA"), f"{sg}*{phi}", "Recent days matter more"),
        ("Filtered historical", nx("VaR Filtered historical"), f"-SUMPRODUCT(({WS}<=-C14/{sg}+1E-12)*{WS})/SUMPRODUCT(--({WS}<=-C14/{sg}+1E-12))*{sg}", "Past shocks rescaled to today's volatility"),
        ("GARCH-t", nx("VaR GARCH-t"), "INDEX($C$25:$G$25,MATCH(Confidence,$C$24:$G$24,0))", "Volatility clusters and fades; estimated in Python"),
        ("EVT", nx("VaR EVT"), f"(C16+{nx('EVT beta')}-{nx('EVT xi')}*{nx('EVT u')})/(1-{nx('EVT xi')})", "Models only the worst 10% of days; estimated in Python"),
    ]
    for i, (m, v, e, t) in enumerate(rows):
        x = 8 + i; bg = {"bottom": 1, "bottom_color": LINE}
        w.set_row(x - 1, 21)
        w.write(x - 1, 1, m, f(bold=True, **bg))
        w.write_formula(x - 1, 2, "=" + v, f(num_format="0.00%", align="center", **bg))
        w.write_formula(x - 1, 3, "=" + e, f(num_format="0.00%", align="center", **bg))
        w.write_formula(x - 1, 4, f"=C{x}*Position", f(num_format="$#,##0", align="center", bold=True, **bg))
        w.write_formula(x - 1, 5, f"=D{x}*Position", f(num_format="$#,##0", align="center", **bg))
        ten = f"-PERCENTILE({M10},{tail})*Position" if m == "Monte Carlo" else f"E{x}*SQRT(10)"
        w.write_formula(x - 1, 6, "=" + ten, f(num_format="$#,##0", align="center", **bg))
        w.write(x - 1, 7, t, f(font_color=MUTED, **bg))
    w.conditional_format("E8:E16", {"type": "data_bar", "bar_color": "#84B9F3", "bar_solid": True, "bar_border_color": "#84B9F3", "min_type": "num", "min_value": 0})
    w.conditional_format("F8:F16", {"type": "data_bar", "bar_color": "#FBD0B8", "bar_solid": True, "bar_border_color": "#FBD0B8", "min_type": "num", "min_value": 0})
    w.write(16, 1, "Ten-day VaR: one-day VaR x square root of 10, except Monte Carlo, which compounds ten simulated days.", note)
    w.write(17, 1, "Highest / lowest VaR", f(bold=True)); w.write_formula(17, 2, "=MAX(C8:C16)/MIN(C8:C16)", f(num_format='0.0"x"', align="center", bold=True))
    w.write(17, 3, "Choosing the model changes the answer this much.", note)
    B.h2(w, 21, 1, "GARCH shortfall from Python, by confidence level")
    w.write(23, 1, "Confidence", txt); w.write(24, 1, "Expected Shortfall", txt)
    for i, l in enumerate(LEVELS):
        w.write_number(23, 2 + i, l, f(num_format="0.0%", align="center", font_color="#0000FF"))
        w.write_number(24, 2 + i, ges[i], val)

    # ------------------------------------------------ Backtest
    w = ws["Backtest"]
    B.h2(w, 5, 1, "Scoreboard")
    B.head(w, 6, 1, ["Model", "Days tested", "Breaches", "Expected", "Breach rate", "Kupiec p", "Right number?", "Clusters p", "No clusters?", "Average VaR", "Last 250 days", "Basel zone (99%)", "Breach after breach", "Breach after calm"])
    l250 = lambda h: f"Engine!${c_[h]}${last - 249}:${c_[h]}${last}"
    for i, m in enumerate(MODELS):
        x = 8 + i; h = "Hit " + m; a = f"{c_[h]}"
        prev, cur = f"Engine!${a}${fr}:${a}${last - 1}", f"Engine!${a}${fr + 1}:${a}${last}"
        n01, n11 = f"N(COUNTIFS({prev},0,{cur},1))", f"N(COUNTIFS({prev},1,{cur},1))"
        w.set_row(x - 1, 21); bg = {"bottom": 1, "bottom_color": LINE, "align": "center"}
        w.write(x - 1, 1, m, f(bold=True, bottom=1, bottom_color=LINE))
        ll = lambda n0, n1, p: f"(IF({n0}=0,0,{n0}*LN(1-{p}))+IF({n1}=0,0,{n1}*LN({p})))"
        n00, n10 = f"COUNTIFS({prev},0,{cur},0)", f"COUNTIFS({prev},1,{cur},0)"
        fs = [
            (f"COUNT({col(h)})", "#,##0"), (f"SUM({col(h)})", "0"), (f"C{x}*(1-Confidence)", "0.0"), (f"D{x}/C{x}", "0.0%"),
            (f"CHIDIST(MAX(0,-2*({ll(f'(C{x}-D{x})', f'D{x}', '(1-Confidence)')}-{ll(f'(C{x}-D{x})', f'D{x}', f'F{x}')})),1)", "0.000"),
            (f'IF(G{x}>=0.05,"✓ yes","✗ no")', "@"),
            (f"CHIDIST(MAX(0,-2*(IF(D{x}=0,0,(R{x}+T{x})*LN(1-(S{x}+U{x})/(C{x}-1))+(S{x}+U{x})*LN((S{x}+U{x})/(C{x}-1)))-{ll(f'R{x}', f'S{x}', f'(S{x}/(R{x}+S{x}))')}-IF(T{x}+U{x}=0,0,{ll(f'T{x}', f'U{x}', f'(U{x}/(T{x}+U{x}))')}))),1)", "0.000"),
            (f'IF(I{x}>=0.05,"✓ yes","✗ no")', "@"),
            (f'AVERAGEIFS({col("VaR " + m)},{col("Test day")},1)', "0.0%"),
            (f"SUM({l250(h)})", "0"),
            (f'IF(ABS(Confidence-0.99)>0.0001,"99% only",IF(L{x}<=4,"● Green",IF(L{x}<=9,"● Yellow","● Red")))', "@"),
            (f"IF(T{x}+U{x}=0,0,U{x}/(T{x}+U{x}))", "0.0%"), (f"S{x}/(R{x}+S{x})", "0.0%"),
        ]
        for j, (s, nf) in enumerate(fs):
            w.write_formula(x - 1, 2 + j, "=" + s, f(num_format=nf, **bg))
        for j, s in enumerate((n00, n01, n10, n11)):
            w.write_formula(x - 1, 17 + j, "=" + s, f(font_color=MUTED, align="center"))
    B.head(w, 6, 17, ["Calm to calm", "Calm to breach", "Breach to calm", "Breach to breach"])
    w.set_column(15, 16, 2); w.set_column(17, 20, 10)
    for rg in ("H8:H15", "J8:J15"):
        w.conditional_format(rg, {"type": "text", "criteria": "begins with", "value": "✓", "format": wb.add_format({"font_color": "#006C10", "bg_color": "#DDF3E0"})})
        w.conditional_format(rg, {"type": "text", "criteria": "begins with", "value": "✗", "format": wb.add_format({"font_color": "#A31D1E", "bg_color": "#FADCDC"})})
    for t, cc in (("● Green", "#0AAC23"), ("● Yellow", "#B37800"), ("● Red", RED)):
        w.conditional_format("M8:M15", {"type": "cell", "criteria": "==", "value": f'"{t}"', "format": wb.add_format({"font_color": cc, "bold": True})})
    w.conditional_format("D8:D15", {"type": "data_bar", "bar_color": "#84B9F3", "bar_solid": True, "bar_border_color": "#84B9F3", "min_type": "num", "min_value": 0})
    w.write(15, 1, "✓ means the test does not reject the model at the 5% level. It does not prove the model is right.", note)
    B.h2(w, 17, 1, "Breaches by year")
    years = [y for y in sorted(set(r.index.year)) if (r.index.year[C.WINDOW:] == y).sum() > 20]
    B.head(w, 18, 1, ["Model"] + [str(y) for y in years])
    for i, m in enumerate(MODELS):
        w.set_row(19 + i, 21)
        w.write(19 + i, 1, m, f(bold=True))
        for j, y in enumerate(years):
            w.write_formula(19 + i, 2 + j, f"=COUNTIFS({col('Year')},{y},{col('Hit ' + m)},1)", f(num_format="0", align="center", border=2, border_color="#FFFFFF"))
    w.conditional_format(19, 2, 18 + len(MODELS), 1 + len(years), {"type": "2_color_scale", "min_color": "#F3F8FE", "max_color": "#519CED"})
    c = wb.add_chart({"type": "scatter", "subtype": "straight"})
    dates = f"=Engine!$A${first + C.WINDOW}:$A${last}"
    rg = lambda h: f"=Engine!${c_[h]}${first + C.WINDOW}:${c_[h]}${last}"
    for h, nme, cc, wd, dash in (("Range low", "Normal range, low", "#9AA3B0", 1.25, "dash"), ("Range high", "Normal range, high", "#9AA3B0", 1.25, "dash"),
                                 ("Cum. Historical", "Historical", BLUE, 2.25, "solid"), ("Cum. EWMA", "EWMA", ORANGE, 2.25, "solid"), ("Cum. EVT", "EVT", AQUA, 2.25, "solid")):
        c.add_series({"name": nme, "categories": dates, "values": rg(h), "line": {"color": cc, "width": wd, "dash_type": dash}, "marker": {"type": "none"}})
    chart_base(c, "Breach race: breaches so far against the normal range (90%)", 1010, 340)
    d0, d1 = pd.Timestamp(years[0], 1, 1), pd.Timestamp(years[-1] + 1, 1, 1)
    xl = lambda t: (t - pd.Timestamp("1899-12-30")).days
    XD = {**AX, "min": xl(d0), "max": xl(d1), "major_unit": 365.25, "num_format": "yyyy", "major_gridlines": {"visible": False}, "label_position": "low"}
    c.set_x_axis(XD); c.set_y_axis({**AX, "min": 0})
    w.insert_chart(29, 1, c)

    # list of breaches for the charts
    B.h2(w, 48, 1, "Every breach of the historical model")
    B.head(w, 49, 1, ["No.", "Date", "Return", "Loss / VaR", "Cause"])
    NB = 160
    for i in range(NB):
        x = 51 + i
        k = f"MATCH({i + 1},{col('Hit no.')},0)"
        kc = f"MATCH(MIN({i + 1},$D$8),{col('Hit no.')},0)"
        vis = lambda body: f'=IF({i + 1}>$D$8,"",{body})'
        w.write_formula(x - 1, 1, vis(i + 1), num)
        w.write_formula(x - 1, 2, vis(f"INDEX(Engine!$A${fr}:$A${last},{k})"), f(num_format="dd mmm yyyy", align="center"))
        w.write_formula(x - 1, 3, vis(f"INDEX({col('PHG return')},{k})"), pct)
        w.write_formula(x - 1, 4, vis(f"INDEX({col('Loss / VaR')},{k})"), f(num_format='0.0"x"', align="center"))
        w.write_formula(x - 1, 5, vis(f'IF(INDEX({col("Market day")},{k})=1,"Market","Company")'), f(align="center"))
        # chart points: after the last breach the final point repeats, so nothing extra is drawn
        w.write_formula(x - 1, 23, f"=IF($D$8=0,{xl(d0)},INDEX(Engine!$A${fr}:$A${last},{kc}))", f(num_format="dd mmm yyyy"))
        w.write_formula(x - 1, 24, f"=IF($D$8=0,0,INDEX({col('PHG return')},{kc}))", pct)
    w.conditional_format(50, 4, 49 + NB, 4, {"type": "data_bar", "bar_color": "#F5A6A6", "bar_solid": True, "bar_border_color": "#F5A6A6", "min_type": "num", "min_value": 0})
    w.conditional_format(50, 5, 49 + NB, 5, {"type": "cell", "criteria": "==", "value": '"Company"', "format": wb.add_format({"font_color": BLUE, "bold": True})})
    w.write(49, 7, "Market day: the S&P 500 broke its own VaR, or beta explains at least half of the loss.", note)

    # ------------------------------------------------ Dashboard body
    kpi = [("VaR, 1 day, historical", "=Models!E8", "$#,##0", '="at "&TEXT(Confidence,"0.0%")&" confidence"'),
           ("Expected Shortfall", "=Models!F8", "$#,##0", '="average loss once VaR breaks"'),
           ("VaR breaches", "=Backtest!D8", "0", '="expected "&TEXT(Backtest!E8,"0")&" in "&TEXT(Backtest!C8,"#,##0")&" days"'),
           ("Worst breach", f"=MAX({col('Loss / VaR')})", '0.0"x VaR"', f'=TEXT(INDEX(Engine!$A${fr}:$A${last},MATCH(MAX({col("Loss / VaR")}),{col("Loss / VaR")},0)),"dd mmm yyyy")'),
           ("Company-specific breaches", f"=IF(Backtest!D8=0,0,1-COUNTIFS({col('Hit Historical')},1,{col('Market day')},1)/Backtest!D8)", "0%", '="the rest came with the market"')]
    d.set_row(8, 8)
    for rr, hh in ((9, 18), (10, 34), (11, 18), (12, 8)):
        d.set_row(rr, hh)
    for i, (l, v, nf, sub) in enumerate(kpi):
        a, b = 1 + i * 12, 11 + i * 12
        d.merge_range(9, a, 9, b, "  " + l, f(bg_color=PANEL, font_color=MUTED, left=5, left_color=BLUE))
        d.merge_range(10, a, 10, b, "", f(bg_color=PANEL, left=5, left_color=BLUE))
        d.write_formula(10, a, v, f(bg_color=PANEL, left=5, left_color=BLUE, bold=True, font_size=22, font_color=NAVY, num_format=nf, align="left", indent=1))
        d.merge_range(11, a, 11, b, "", f(bg_color=PANEL, left=5, left_color=BLUE))
        d.write_formula(11, a, sub, f(bg_color=PANEL, left=5, left_color=BLUE, font_color=MUTED, font_size=9, indent=1))

    c = wb.add_chart({"type": "scatter", "subtype": "straight"})
    c.add_series({"name": "Daily return", "categories": dates, "values": rg("PHG return"), "line": {"none": True},
                  "marker": {"type": "circle", "size": 2, "fill": {"color": "#B4BECC"}, "border": {"none": True}}})
    c.add_series({"name": "Limit (minus VaR)", "categories": dates, "values": rg("Minus VaR"), "line": {"color": BLUE, "width": 2}, "marker": {"type": "none"}})
    c.add_series({"name": "Breach", "categories": f"=Backtest!$X$51:$X${50 + NB}", "values": f"=Backtest!$Y$51:$Y${50 + NB}", "line": {"none": True},
                  "marker": {"type": "x", "size": 8, "border": {"color": RED, "width": 2}, "fill": {"none": True}}})
    ws["Backtest"].set_column(23, 24, 11, None, {"hidden": True})
    chart_base(c, "Daily returns against the historical VaR limit", 1239, 336); c.show_hidden_data()
    c.set_x_axis(XD); c.set_y_axis({**AX, "num_format": "0%", "min": -.2, "max": .3, "major_unit": .1})
    d.insert_chart(13, 1, c)
    for rr in range(13, 30):
        d.set_row(rr, 15)

    # calendar heat map
    top = 31
    d.set_row(top - 1, 10); d.set_row(top, 24)
    d.merge_range(top, 1, top, 24, "A year of trading, day by day", f(bold=True, font_size=13, font_color=NAVY))
    d.merge_range(top, 25, top, 28, "Year", f(font_color=MUTED, align="right"))
    d.merge_range(top, 29, top, 33, 2024, f(**inp)); YR = f"$AD${top + 1}"
    d.data_validation(top, 29, top, 29, {"validate": "list", "source": years})
    d.merge_range(top, 35, top, 60, "Orange: loss. Blue: gain. Dark red with a cross: VaR breach.", note)
    for j, dn in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri")):
        rr = top + 2 + j; d.set_row(rr, 17)
        d.merge_range(rr, 1, rr, 2, dn, f(font_color=MUTED, font_size=9))
        for k in range(54):
            day = f"DATE({YR},1,1)-WEEKDAY(DATE({YR},1,1),2)+{1 + 7 * k + j}"
            at = f"MATCH({day},Engine!$A${first}:$A${last},0)"
            hit = f'INDEX(Engine!${c_["Hit Historical"]}${first}:${c_["Hit Historical"]}${last},{at})'
            d.write_formula(rr, 4 + k, f'=IF(YEAR({day})<>{YR},"",IFERROR(IF(N({hit})=1,"×",INDEX(Engine!$C${first}:$C${last},{at})),""))',
                            f(num_format=";;;@", border=1, border_color="#FFFFFF", align="center", bold=True))
    for m in range(12):
        d.write(top + 1, 4 + int(round(m * 4.35)), "JFMAMJJASOND"[m], f(font_color=MUTED, font_size=9, align="center"))
    r0, r1 = top + 2, top + 6
    d.conditional_format(r0, 4, r1, 57, {"type": "cell", "criteria": "==", "value": '"×"',
                                         "format": wb.add_format({"bg_color": "#8F1010", "font_color": "#FFFFFF"}), "stop_if_true": True})
    d.conditional_format(r0, 4, r1, 57, {"type": "3_color_scale", "min_type": "num", "mid_type": "num", "max_type": "num", "min_value": -.05, "mid_value": 0, "max_value": .05,
                                         "min_color": ORANGE, "mid_color": "#EFEFEF", "max_color": BLUE})
    # model bars and verdict
    rr = top + 8
    d.set_row(rr - 1, 10)
    c = wb.add_chart({"type": "bar", "subtype": "stacked"})
    w = ws["Models"]
    w.write(6, 9, "Gap to shortfall", f(font_color=MUTED, font_size=9)); w.set_column(9, 9, 14, None, {"hidden": True})
    for x in range(8, 17):
        w.write_formula(x - 1, 9, f"=F{x}-E{x}", f(num_format="$#,##0", font_color=MUTED, align="center"))
    c.add_series({"name": "VaR", "categories": "=Models!$B$8:$B$16", "values": "=Models!$E$8:$E$16", "fill": {"color": BLUE}, "gap": 55,
                  "data_labels": {"value": True, "font": {"color": "#FFFFFF", "size": 9, "name": "Arial"}, "num_format": "$#,##0"}})
    c.add_series({"name": "Extra loss in the average breach (Expected Shortfall)", "categories": "=Models!$B$8:$B$16", "values": "=Models!$J$8:$J$16", "fill": {"color": PALE}})
    chart_base(c, "Nine models, one position", 620, 380); c.show_hidden_data()
    c.set_y_axis({**AX, "reverse": True, "major_gridlines": {"visible": False}}); c.set_x_axis({**AX, "num_format": "$#,##0", "label_position": "high"})
    d.insert_chart(rr, 1, c)
    b0 = 32
    d.set_row(rr, 24)
    d.merge_range(rr, b0, rr, 59, "What the model says", f(bold=True, font_size=13, font_color=NAVY))
    says = [
        '="The historical model was broken "&Backtest!D8&" times against "&TEXT(Backtest!E8,"0")&" expected. The count test "&IF(Backtest!G8>=0.05,"does not reject it.","rejects it.")',
        '="But the size is not under control: the worst breach was "&TEXT(MAX(Backtest!$E$51:$E$210),"0.0")&" times the limit."',
        '="Reacting faster to volatility "&IF(Backtest!D12>Backtest!D8,"does not help here: EWMA was broken "&Backtest!D12&" times, because news arrives on calm days.","helps here: EWMA was broken only "&Backtest!D12&" times.")',
        '="The ten largest days hold "&TEXT(Jumps!$C$34,"0%")&" of all variance since 2020."',
        '="EUR/USD adds "&TEXT(Currency!D9,"0%")&" of the risk. The rest is Philips itself and closing-time differences."',
        '="A repeat of the China warning (28 Oct 2024) would cost "&TEXT(Stress!F16,"$#,##0")&", or "&TEXT(Stress!F16/Models!E8,"0.0")&" times today\'s VaR."',
    ]
    for i, s in enumerate(says):
        q0 = rr + 1 + i * 3
        for t in range(3):
            d.set_row(q0 + t, 17)
        d.merge_range(q0, b0, q0 + 1, b0, "", f())
        d.write(q0, b0, "●", f(font_color=BLUE, align="center", valign="top"))
        d.merge_range(q0, b0 + 1, q0 + 1, 59, "", f())
        d.write_formula(q0, b0 + 1, s, f(text_wrap=True, font_size=11, valign="top"))
    d.merge_range(rr + 20, 1, rr + 20, 60, f"Prices to {r.index[-1]:%d %B %Y}. Source: Yahoo Finance. Educational project, not investment advice.", note)
    d.freeze_panes(5, 0)
    d.set_zoom(100)

    # ------------------------------------------------ Jumps
    w = ws["Jumps"]
    B.head(w, 6, 1, ["Date", "PHG", "Size of the move", "S&P 500", "Cause", "What happened", "Detail", "Source"])
    es = ev.sort_values("return")
    for i, e in enumerate(es.itertuples()):
        x = 7 + i; w.set_row(x, 20); bg = {"bottom": 1, "bottom_color": LINE}
        w.write_datetime(x, 1, e.date, f(num_format="dd mmm yyyy", align="left", **bg))
        m = f"MATCH(B{x + 1},Engine!$A${first}:$A${last},0)"
        w.write_formula(x, 2, f"=INDEX(Engine!$C${first}:$C${last},{m})", f(num_format="+0.0%;-0.0%", align="center", bold=True, **bg))
        w.write_formula(x, 3, f"=C{x + 1}", f(**bg))
        w.write_formula(x, 4, f"=INDEX(Engine!{SR},{m})", f(num_format="+0.0%;-0.0%", align="center", **bg))
        w.write(x, 5, e.category, f(align="center", **bg)); w.write(x, 6, e.label, f(bold=True, **bg)); w.write(x, 7, e.detail, f(**bg))
        if e.source.startswith("http"):
            w.write_url(x, 8, e.source, f(font_color=BLUE, align="center", **bg), "Open link")
        else:
            w.write(x, 8, "Price data", f(font_color=MUTED, align="center", **bg))
    w.conditional_format("D8:D25", {"type": "data_bar", "bar_only": True, "bar_color": "#519CED", "bar_negative_color": ORANGE, "bar_solid": True, "bar_no_border": True, "bar_axis_position": "middle", "bar_axis_color": "#9AA3B0", "min_type": "num", "max_type": "num", "min_value": -.27, "max_value": .27})
    w.conditional_format("F8:F25", {"type": "cell", "criteria": "==", "value": '"Company"', "format": wb.add_format({"font_color": BLUE, "bold": True})})
    B.h2(w, 27, 1, "How few days create the risk")
    B.head(w, 28, 1, ["Largest days", "Share of all variance"])
    for i, k in enumerate((1, 2, 3, 5, 10, 20, 50, 100, 250, 500)):
        w.write_number(29 + i, 1, k, f(align="left", num_format="0"))
        AR = f"Engine!$C${first}:$C${last}"
        # squared returns above the k-th largest absolute move
        w.write_formula(29 + i, 2, f"=SUMPRODUCT(({AR}^2>=LARGE(Weekly!$J$6:$J${5 + N},B{30 + i})-1E-15)*{AR}^2)/SUMSQ({AR})", pct)
    c = wb.add_chart({"type": "scatter", "subtype": "smooth_with_markers"})
    c.add_series({"name": "Share of variance", "categories": "=Jumps!$B$30:$B$39", "values": "=Jumps!$C$30:$C$39", "line": {"color": BLUE, "width": 2.5},
                  "marker": {"type": "circle", "size": 7, "fill": {"color": BLUE}, "border": {"color": "#FFFFFF"}}, "data_labels": {"value": True, "position": "right", "num_format": "0%", "font": {"name": "Arial", "size": 9, "color": INK}}})
    chart_base(c, "Share of variance held by the largest days (log scale)", 740, 300, None)
    c.set_x_axis({**AX, "log_base": 10, "min": 1, "max": 1000, "major_gridlines": {"visible": False}, "name": "Number of largest days"}); c.set_y_axis({**AX, "num_format": "0%", "min": 0, "max": 1})
    w.insert_chart(27, 4, c)

    # ------------------------------------------------ Weekly + Currency
    wk.set_column(0, 9, 12)
    wk.write(0, 0, "Weekly prices (Wednesday) and log returns; column J holds squared daily returns for the Jumps sheet.", f(bold=True))
    W = px[["PHG", "PHIA", "EURUSD"]].ffill().resample("W-WED").last()
    B.head(wk, 4, 0, ["Week to", "PHG, USD", "PHIA, EUR", "EUR/USD", "PHG", "PHIA", "EUR/USD", "Timing gap", "", "Squared daily"])
    for i, (day, q_) in enumerate(W.iterrows()):
        x = 6 + i
        wk.write_datetime(x - 1, 0, min(day, px.index[-1]), f(num_format="dd mmm yyyy", align="left"))
        for j in range(3):
            wk.write_number(x - 1, 1 + j, q_.iloc[j], f(num_format="0.0000", font_color="#0000FF", align="center"))
        if i:
            for j in range(3):
                wk.write_formula(x - 1, 4 + j, f"=LN({L(1 + j)}{x}/{L(1 + j)}{x - 1})", p4)
            wk.write_formula(x - 1, 7, f"=E{x}-F{x}-G{x}", p4)
    for i in range(N):
        wk.write_formula(5 + i, 9, f"=Engine!C{first + i}^2", f(num_format="0.000000", align="center"))
    NW = len(W); wr = lambda c: f"Weekly!${c}$7:${c}${5 + NW}"
    w = ws["Currency"]
    B.head(w, 6, 1, ["Part of the risk", "Own volatility, year", "Share of risk", "Adds to volatility"])
    for i, (nme, cc) in enumerate((("Philips share in euro", "F"), ("EUR/USD", "G"), ("Closing-time gap", "H"))):
        x = 8 + i; w.set_row(x - 1, 21)
        w.write(x - 1, 1, nme, f(bold=True))
        w.write_formula(x - 1, 2, f"=STDEV({wr(cc)})*SQRT(52)", pct)
        w.write_formula(x - 1, 3, f"=COVAR({wr(cc)},{wr('E')})/VARP({wr('E')})", pct)
        w.write_formula(x - 1, 4, f"=D{x}*$C$11", pct)
    w.set_row(10, 22); tot = dict(bold=True, top=2, top_color=NAVY)
    w.write(10, 1, "PHG in dollars", f(**tot)); w.write_formula(10, 2, f"=STDEV({wr('E')})*SQRT(52)", f(num_format="0.0%", align="center", **tot))
    w.write_formula(10, 3, "=SUM(D8:D10)", f(num_format="0.0%", align="center", **tot)); w.write_formula(10, 4, "=SUM(E8:E10)", f(num_format="0.0%", align="center", **tot))
    w.conditional_format("D8:D10", {"type": "data_bar", "bar_color": "#84B9F3", "bar_solid": True, "bar_no_border": True, "min_type": "num", "min_value": 0, "max_type": "num", "max_value": 1})
    w.merge_range(11, 1, 13, 4, "Share of risk = covariance with PHG / variance of PHG, so the parts add up to 100%. Closing-time gap: Amsterdam closes hours before New York, and the EUR/USD price is taken at another moment again.", wrap)
    # waterfall helper
    B.head(w, 6, 6, ["Market risk, all days", "Value"])
    AR, AS = f"Engine!$C${first}:$C${last}", f"Engine!{SR}"
    for i, (n_, s_, fm) in enumerate((("Beta to the S&P 500", f"SLOPE({AR},{AS})", dec), ("Variance explained by market", f"RSQ({AR},{AS})", pct),
                                      ("VaR, unhedged", f"-PERCENTILE({AR},1-Confidence)", pct2), ("VaR after hedging the market", f"-PERCENTILE(Weekly!$K$6:$K${5 + N},1-Confidence)", pct2), ("Risk removed by the hedge", "1-H11/H10", pct))):
        w.write(7 + i, 6, n_, f(bold=i == 4)); w.write_formula(7 + i, 7, "=" + s_, fm)
    wk.write(4, 10, "Hedged return", f(bold=True, font_color="#FFFFFF", bg_color=BLUE, text_wrap=True, align="center"))
    for i in range(N):
        wk.write_formula(5 + i, 10, f"=Engine!C{first + i}-Currency!$H$8*Engine!{c_['S&P 500 return']}{first + i}", p4)
    w.write(16, 1, "Chart helper", note)
    for i, (n_, base_, v_, t_) in enumerate((("Philips share", "0", "E8", "0"), ("EUR/USD", "E8", "E9", "0"), ("Closing-time gap", "E8+E9", "E10", "0"), ("PHG in dollars", "0", "0", "E11"))):
        w.write(17 + i, 1, n_, note)
        for j, s_ in enumerate((base_, v_, t_)):
            w.write_formula(17 + i, 2 + j, "=" + s_, f(num_format="0.0%;-0.0%;;", font_color=MUTED, font_size=9, align="center"))
    c = wb.add_chart({"type": "column", "subtype": "stacked"})
    cat = "=Currency!$B$18:$B$21"; dl = {"value": True, "num_format": "0.0%;-0.0%;;", "font": {"name": "Arial", "size": 10, "bold": True, "color": INK}}
    c.add_series({"name": "Base", "categories": cat, "values": "=Currency!$C$18:$C$21", "fill": {"none": True}, "border": {"none": True}, "gap": 60})
    c.add_series({"name": "Part", "categories": cat, "values": "=Currency!$D$18:$D$21", "fill": {"color": "#84B9F3"}, "data_labels": dl})
    c.add_series({"name": "Total", "categories": cat, "values": "=Currency!$E$18:$E$21", "fill": {"color": "#5FD3BC"}, "data_labels": dl})
    chart_base(c, "What builds the annual volatility of PHG", 620, 330, None)
    c.set_x_axis({**AX, "major_gridlines": {"visible": False}}); c.set_y_axis({**AX, "num_format": "0%", "min": 0})
    w.insert_chart(15, 1, c, {"object_position": 1})

    # ------------------------------------------------ Stress
    w = ws["Stress"]
    st = drivers.stress(px, ev)
    B.head(w, 6, 1, ["Scenario", "Share, EUR", "EUR/USD", "PHG move", "Loss, USD", "Based on"])
    hyp = {n: (a, b) for n, a, b in drivers.HYPOTHETICAL}
    x = 8
    PA = f"Data!$B$5:$B${4 + len(px)}"; DA = f"Data!$A$5:$A${4 + len(px)}"
    periods = {n: (a, b) for n, a, b in drivers.WINDOWS}
    order = pd.concat([st[st.Type == "Hypothetical"], st[st.Type == "Period replay"], st[st.Type == "One-day replay"]])
    for s in order.itertuples():
        w.set_row(x - 1, 20); bg = {"bottom": 1, "bottom_color": LINE}
        w.write(x - 1, 1, s.Scenario, f(bold=True, **bg))
        if s.Type == "Hypothetical":
            a, b = hyp[s.Scenario]
            w.write_number(x - 1, 2, a, f(num_format="+0%;-0%;0%", **inp)); w.write_number(x - 1, 3, b, f(num_format="+0%;-0%;0%", **inp))
            w.write_formula(x - 1, 4 - 0, f"=(1+C{x})*(1+D{x})-1", f(num_format="0.0%", align="center", **bg))
        else:
            w.write_blank(x - 1, 2, None, f(**bg)); w.write_blank(x - 1, 3, None, f(**bg))
            if s.Type == "Period replay":
                a, b = (pd.Timestamp(t) for t in periods[s.Scenario])
                fx_ = f"=INDEX({PA},MATCH(DATE({b.year},{b.month},{b.day}),{DA},1))/INDEX({PA},MATCH(DATE({a.year},{a.month},{a.day}),{DA},1))-1"
            else:
                t = pd.Timestamp(s.Detail)
                fx_ = f"=INDEX(Engine!$C${first}:$C${last},MATCH(DATE({t.year},{t.month},{t.day}),Engine!$A${first}:$A${last},0))"
            w.write_formula(x - 1, 4, fx_, f(num_format="0.0%", align="center", **bg))
        w.write_formula(x - 1, 5, f"=-E{x}*Position", f(num_format="$#,##0;-$#,##0", align="center", bold=True, **bg))
        w.write(x - 1, 6, "Author's assumption" if s.Type == "Hypothetical" else s.Detail, f(font_color=MUTED, font_size=9, **bg))
        x += 1
    w.conditional_format(7, 5, x - 2, 5, {"type": "data_bar", "bar_color": "#F9B796", "bar_solid": True, "bar_no_border": True, "min_type": "num", "min_value": 0})
    china = 8 + list(order.Scenario).index("China sales warning")
    assert china == 16
    w.set_row(5, 24)
    w.write(5, 8, "Shock map: profit or loss when both move", f(bold=True, font_size=13, font_color=NAVY))
    w.write(6, 8, "EUR/USD \\ Share", f(bold=True, font_color="#FFFFFF", bg_color=BLUE, align="center", text_wrap=True, font_size=9))
    ss, fxs = (-.30, -.20, -.10, 0, .10, .20, .30), (.10, .075, .05, .025, 0, -.025, -.05, -.075, -.10)
    for j, v in enumerate(ss):
        w.write_number(6, 9 + j, v, f(bold=True, font_color="#FFFFFF", bg_color=BLUE, align="center", num_format="+0%;-0%;0%"))
    for i, v in enumerate(fxs):
        w.write_number(7 + i, 8, v, f(bold=True, align="center", num_format="+0.0%;-0.0%;0.0%", bg_color=PANEL))
        for j in range(7):
            w.write_formula(7 + i, 9 + j, f"=((1+{L(9 + j)}$7)*(1+$I{8 + i})-1)*Position", f(num_format="$#,##0;-$#,##0;0", align="center", border=1, border_color="#FFFFFF"))
    w.conditional_format(7, 9, 15, 15, {"type": "3_color_scale", "mid_type": "num", "mid_value": 0, "min_color": ORANGE, "mid_color": "#F7F7F7", "max_color": "#6AABF1"})
    w.write(x, 1, "Replays use actual PHG returns applied to today's position.", note)

    # ------------------------------------------------ Peers
    pn = {"PHG": "Philips", "GEHC": "GE HealthCare", "SHL": "Siemens Healthineers"}
    P = px[["PHG", "GEHC", "SHL", "SPX"]].dropna()
    pe.set_column(0, 12, 12)
    pe.write(0, 0, "Dates on which all three shares and the S&P 500 traded.", f(bold=True))
    B.head(pe, 4, 0, ["Date", *P.columns, *[f"{c} return" for c in P.columns], *[f"{c} drawdown" for c in list(pn)]])
    for i, (day, q_) in enumerate(P.iterrows()):
        x = 6 + i
        pe.write_datetime(x - 1, 0, day, f(num_format="dd mmm yyyy", align="left"))
        for j in range(4):
            pe.write_number(x - 1, 1 + j, q_.iloc[j], f(num_format="#,##0.00", font_color="#0000FF", align="center"))
            if i:
                pe.write_formula(x - 1, 5 + j, f"={L(1 + j)}{x}/{L(1 + j)}{x - 1}-1", p4)
        for j in range(3):
            pe.write_formula(x - 1, 9 + j, f"={L(1 + j)}{x}/MAX({L(1 + j)}$6:{L(1 + j)}{x})-1", p4)
    NP = len(P)
    w = ws["Peers"]
    B.head(w, 6, 1, ["Measure", *pn.values()])
    pr = lambda j: f"PeerData!${L(5 + j)}$7:${L(5 + j)}${5 + NP}"
    ms = [("Annual volatility", lambda j, x: f"STDEV({pr(j)})*SQRT(252)", "0.0%"), ("VaR, 1 day", lambda j, x: f"-PERCENTILE({pr(j)},1-Confidence)", "0.0%"),
          ("Expected Shortfall", lambda j, x: f"-SUMPRODUCT(({pr(j)}<=-{L(2 + j)}{x - 1}+1E-12)*{pr(j)})/SUMPRODUCT(--({pr(j)}<=-{L(2 + j)}{x - 1}+1E-12))", "0.0%"),
          ("Worst day", lambda j, x: f"-MIN({pr(j)})", "0.0%"), ("Largest fall from a peak", lambda j, x: f"-MIN(PeerData!${L(9 + j)}$6:${L(9 + j)}${5 + NP})", "0.0%"),
          ("Beta to the S&P 500", lambda j, x: f"SLOPE({pr(j)},{pr(3)})", "0.00"), ("Excess kurtosis", lambda j, x: f"KURT({pr(j)})", "0.0"),
          ("Days beyond 5%", lambda j, x: f'COUNTIF({pr(j)},">0.05")+COUNTIF({pr(j)},"<-0.05")', "0")]
    for i, (n_, fn, nf) in enumerate(ms):
        x = 8 + i; w.set_row(x - 1, 22)
        w.write(x - 1, 1, n_, f(bold=True))
        for j in range(3):
            w.write_formula(x - 1, 2 + j, "=" + fn(j, x), f(num_format=nf, align="center"))
        w.conditional_format(x - 1, 2, x - 1, 4, {"type": "data_bar", "bar_color": "#B6D5F8", "bar_solid": True, "bar_no_border": True, "min_type": "num", "min_value": 0})
    w.write(16, 1, f"{NP - 1:,} common returns since {P.index[0]:%d %B %Y}. GE HealthCare was listed in December 2022.", note)
    c = wb.add_chart({"type": "scatter", "subtype": "straight"})
    for j, (cc, n_) in enumerate(zip((BLUE, ORANGE, AQUA), pn.values())):
        c.add_series({"name": n_, "categories": f"=PeerData!$A$6:$A${5 + NP}", "values": f"=PeerData!${L(9 + j)}$6:${L(9 + j)}${5 + NP}", "line": {"color": cc, "width": 1.75}, "marker": {"type": "none"}})
    chart_base(c, "Fall from the last peak", 620, 330)
    c.set_x_axis({**XD, "min": xl(pd.Timestamp("2023-01-02"))}); c.set_y_axis({**AX, "num_format": "0%", "max": 0})
    w.insert_chart(6, 6, c)

    # ------------------------------------------------ Python Lab
    w = ws["Python Lab"]
    B.h2(w, 5, 1, "Excel against Python")
    B.head(w, 6, 1, ["Model", "Excel VaR", "Python VaR", "Difference", "Check"])
    base = models.current(r, .99, garch=garch, evt=evt)
    default = f"AND(ABS(Confidence-0.99)<0.00001,Window={C.WINDOW},ABS(Lambda-{C.LAMBDA})<0.00001)"
    for i, (m, *_) in enumerate(rows):
        x = 8 + i; w.set_row(x - 1, 20)
        w.write(x - 1, 1, m, f(bold=True)); w.write_formula(x - 1, 2, f"=Models!C{x}", f(num_format="0.0000%", align="center"))
        w.write_number(x - 1, 3, base.VaR[m], f(num_format="0.0000%", align="center", font_color="#0000FF"))
        w.write_formula(x - 1, 4, f"=C{x}-D{x}", f(num_format="0.0000%", align="center"))
        w.write_formula(x - 1, 5, f'=IF({default},IF(ABS(E{x})<0.000005,"✓ match","✗ differs"),"inputs changed")', f(align="center"))
    w.conditional_format("F8:F16", {"type": "text", "criteria": "begins with", "value": "✓", "format": wb.add_format({"font_color": "#006C10", "bg_color": "#DDF3E0"})})
    w.conditional_format("F8:F16", {"type": "text", "criteria": "begins with", "value": "✗", "format": wb.add_format({"font_color": "#A31D1E", "bg_color": "#FADCDC"})})
    w.write(16, 1, "Python values are for 99% confidence, a 250-day window and decay 0.94.", note)
    imgs = pictures(px, r, ev)
    w.write(5, 7, "Pictures below are drawn by Python (src/charts.py) with default inputs. The live versions are in the Streamlit app.", note)
    w.insert_image(18, 1, str(imgs["ridgeline"]), {"x_scale": .42, "y_scale": .42, "description": "Density of daily returns for each year"})
    w.insert_image(18, 8, str(imgs["cloud"]), {"x_scale": .42, "y_scale": .42, "description": "Simulated profit and loss over ten days"})
    w.insert_image(43, 1, str(imgs["jumps"]), {"x_scale": .42, "y_scale": .42, "description": "Largest moves by date, size and cause"})
    w.insert_image(43, 8, str(imgs["peers"]), {"x_scale": .42, "y_scale": .42, "description": "Return distributions of three peers"})

    # ------------------------------------------------ Python Code
    w = ws["Python Code"]
    src = (C.ROOT / "src" / "models.py").read_text().splitlines()
    ln = f(font_name="Consolas", font_size=9, font_color="#5B6980", bg_color="#121A2B", align="right")
    B.h2(w, 5, 1, "Try it inside Excel")
    w.write(6, 1, "Python in Excel (Microsoft 365): type =PY( in an empty cell, press Tab, paste the block below and press Ctrl+Enter.", note)
    snippet = (C.ROOT / "excel" / "python_in_excel.py").read_text().splitlines()

    def code(row, lines):
        for i, s in enumerate(lines):
            t_ = s.strip()
            colr = "#7F93B2" if t_.startswith("#") or t_.startswith('"""') else "#9DC8F7" if t_.startswith(("def ", "return", "import", "from", "for ", "if ", "with ")) else "#E8EDF6"
            w.write_number(row + i, 1, i + 1, ln)
            w.write_string(row + i, 2, " " + s, f(font_name="Consolas", font_size=9, font_color=colr, bg_color="#121A2B"))
        return row + len(lines)
    e = code(8, snippet)
    B.h2(w, e + 1, 1, "src/models.py")
    code(e + 3, src)

    for n_, a_ in (("Dashboard", (0, 0, rr + 20, G + 1)), ("Models", (0, 0, 25, 8)), ("Backtest", (0, 0, 80, 20)), ("Jumps", (0, 0, 45, 9)), ("Currency", (0, 0, 33, 9)),
                   ("Stress", (0, 0, 24, 15)), ("Peers", (0, 0, 24, 16)), ("Python Lab", (0, 0, 68, 15))):
        ws[n_].print_area(*a_); ws[n_].fit_to_pages(1, 1)
    d.activate(); d.set_first_sheet()
    wb.set_properties({"title": "Philips VaR Model", "author": "Viacheslav Kosianchuk", "comments": "Built with Python and XlsxWriter"})
    wb.close()
    return OUT


def pictures(px, r, ev):
    folder = C.OUT / "charts"
    folder.mkdir(parents=True, exist_ok=True)
    T = ch.LIGHT
    names = {"PHG": "Philips", "GEHC": "GE HealthCare", "SHL": "Siemens Healthineers"}
    p = px[list(names) + ["SPX"]].dropna()[list(names)].pct_change().dropna().rename(columns=names)
    figs = {
        "ridgeline": ch.ridgeline(r, t=T, title="How the shape of risk changed each year"),
        "cloud": ch.probability_cloud(models.monte_carlo_paths(r.iloc[-C.WINDOW:], models.frozen_uniforms(20_000, 10)), C.POSITION, .99, T, "Probability cloud, 10 days, $100,000 position"),
        "jumps": ch.jump_map(ev, T, "What moved the share: 18 largest days"),
        "peers": ch.peer_rain(p, T, f"Same sector, different tails, since {p.index[0]:%B %Y}"),
    }
    out = {}
    for k, fig in figs.items():
        out[k] = folder / f"{k}.png"
        fig.update_layout(height=560).write_image(out[k], width=800, height=560, scale=2)
    return out


if __name__ == "__main__":
    print(build())
