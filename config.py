"""Project-wide settings. Change a number here and every output follows."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"

TICKERS = {
    "PHG": "PHG",          # Philips ADR, New York, USD
    "PHIA": "PHIA.AS",     # Philips ordinary share, Amsterdam, EUR
    "EURUSD": "EURUSD=X",
    "SPX": "^GSPC",
    "SXXP": "^STOXX",
    "GEHC": "GEHC",        # GE HealthCare, USD
    "SHL": "SHL.DE",       # Siemens Healthineers, EUR
}
START = "2020-01-01"

# Yahoo adjusts the Amsterdam line for dividends Philips paid in shares, but not
# the New York line. Value = number of old shares per one new share.
# 2023 dividend ratio: Philips press release, 15 May 2024. The other two are the
# split factors Yahoo itself applies to PHIA.AS on the same ex-dates.
SHARE_DIVIDENDS = {"2020-06-30": 49.2971, "2023-05-11": 22.3906, "2024-05-09": 29.2684}

POSITION = 100_000     # USD
WINDOW = 250           # trading days
LAMBDA = 0.94          # RiskMetrics decay
HORIZON = 10           # days
LEVELS = (0.95, 0.99)
SEED = 7
MC_PATHS = 2_000       # frozen draws, shared with the Excel workbook
