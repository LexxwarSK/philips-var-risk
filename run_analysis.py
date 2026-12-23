"""Rebuild every number in outputs/. Usage: python run_analysis.py [--update]"""
import sys

import pandas as pd

import config as C
from src import backtest, data, drivers, models


def main():
    if "--update" in sys.argv:
        data.update()
    px = data.load()
    r = data.returns(px)
    ev = data.events(px)
    C.OUT.mkdir(exist_ok=True)

    garch, evt = models.garch_path(r), models.evt_path(r)
    garch.to_csv(C.OUT / "garch_path.csv", index_label="date")
    evt.to_csv(C.OUT / "evt_path.csv", index_label="date")

    cur, bts = [], []
    for lv in C.LEVELS:
        cur.append(models.current(r, lv, garch=garch, evt=evt).add_suffix(f" {lv:.0%}"))
        bt = backtest.table(r, models.rolling(r, lv, garch=garch, evt=evt), lv)
        bts.append(bt.assign(Level=lv).reset_index())
    res = {
        "current_var": pd.concat(cur, axis=1),
        "backtest": pd.concat(bts).set_index(["Level", "Model"]),
        "fx_decomposition": drivers.fx_decomposition(px),
        "stress": drivers.stress(px, ev).set_index("Scenario"),
        "peers": drivers.peers(px),
        "jump_concentration": drivers.jump_concentration(r).head(50).set_index("days"),
        "market_split": pd.Series(drivers.market_split(px), name="value").to_frame(),
    }
    for name, df in res.items():
        df.to_csv(C.OUT / f"{name}.csv")
    return px, r, res


if __name__ == "__main__":
    px, r, res = main()
    pd.set_option("display.width", 220, "display.max_columns", 20)
    print(f"{len(r)} returns, {r.index[0].date()} to {r.index[-1].date()}")
    for k, v in res.items():
        print(f"\n== {k}\n{v.head(20).round(4)}")
