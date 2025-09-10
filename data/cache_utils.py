import os

import pandas as pd


def cache_has_data_in_range(data_dir: str, symbol: str, start: str, end: str) -> bool:
    path = os.path.join(data_dir, f"{symbol}.csv")
    if not os.path.exists(path):
        return False
    try:
        df = pd.read_csv(path, parse_dates=["Date"])
        if df.empty:
            return False
        s = pd.to_datetime(start)
        e = pd.to_datetime(end)
        df = df[(df["Date"] >= s) & (df["Date"] <= e)]
        return not df.empty
    except Exception:
        return False


def latest_cached_date(data_dir: str, symbol: str):
    path = os.path.join(data_dir, f"{symbol}.csv")
    if not os.path.exists(path):
        return None
    try:
        df = pd.read_csv(path, parse_dates=["Date"])
        if df.empty:
            return None
        return pd.to_datetime(df["Date"]).max()
    except Exception:
        return None
