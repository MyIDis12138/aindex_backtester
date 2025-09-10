import os
from datetime import date, timedelta

from data.providers import AkShareCSIndexValuationProvider, TushareValuationProvider

SYMS = ["000300.SH", "000905.SH"]
START = (date.today() - timedelta(days=365 * 8)).strftime("%Y-%m-%d")
END = date.today().strftime("%Y-%m-%d")
print("== ENV ==")
print("TUSHARE_TOKEN set:", bool(os.environ.get("TUSHARE_TOKEN")))
print("\n== Tushare Valuation ==")
tv = TushareValuationProvider()
print("available:", tv.available())
for s in SYMS:
    df = tv.fetch_val(s, START, END)
    print(
        s,
        "rows:",
        0 if df is None else len(df),
        "cols:",
        [] if df is None else list(df.columns),
    )
print("\n== AkShare CSIndex Valuation ==")
av = AkShareCSIndexValuationProvider()
print("available:", av.available())
for s in SYMS:
    df = av.fetch_val(s, START, END)
    print(
        s,
        "rows:",
        0 if df is None else len(df),
        "cols:",
        [] if df is None else list(df.columns),
    )
