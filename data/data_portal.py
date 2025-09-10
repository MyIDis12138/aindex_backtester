import os
from collections.abc import Iterable
from dataclasses import dataclass

import pandas as pd

from utils.retry import with_retry


def _read_df(path: str) -> pd.DataFrame:
    if path.lower().endswith(".csv"):
        return pd.read_csv(path, parse_dates=["Date"])
    if path.lower().endswith(".parquet") or path.lower().endswith(".pq"):
        return pd.read_parquet(path)
    raise ValueError(f"Unsupported file format: {path}")


@dataclass
class DataPortal:
    data_dir: str
    calendar_mode: str = "union"
    data_retry: int = 3

    def _find_price_file(self, symbol: str) -> str | None:
        for ext in [".csv", ".parquet", ".pq"]:
            p = os.path.join(self.data_dir, f"{symbol}{ext}")
            if os.path.exists(p):
                return p
        return None

    def _load_price(self, symbol: str) -> pd.DataFrame:
        path = self._find_price_file(symbol)
        if path is None:
            raise FileNotFoundError(f"Missing data for {symbol}")

        def reader():
            df = _read_df(path)
            if "Date" not in df.columns:
                raise ValueError(f"{path} must contain 'Date'")
            df["Date"] = pd.to_datetime(df["Date"])
            df = df.sort_values("Date").drop_duplicates("Date").set_index("Date")
            lower = {c.lower(): c for c in df.columns}
            for k in ["open", "high", "low", "close"]:
                std = k.capitalize()
                if std not in df.columns and k in lower:
                    df[std] = df[lower[k]]
            if "Close" not in df.columns:
                raise ValueError(f"{path} missing 'Close'")
            return df

        return with_retry(reader, retries=self.data_retry)

    def _find_valuation_file(self, symbol: str) -> str | None:
        for ext in ["_valuation.csv", "_valuation.parquet", "_valuation.pq"]:
            p = os.path.join(self.data_dir, f"{symbol}{ext}")
            if os.path.exists(p):
                return p
        return None

    def _load_valuation(self, symbol: str):
        path = self._find_valuation_file(symbol)
        if path is None:
            return None

        def reader():
            df = _read_df(path)
            if "Date" not in df.columns:
                raise ValueError(f"{path} must contain 'Date'")
            df["Date"] = pd.to_datetime(df["Date"]).sort_values()
            df = df.drop_duplicates("Date").set_index("Date")
            for c in list(df.columns):
                lc = str(c).lower()
                if (
                    lc in ("pe", "pe_ttm", "市盈率", "市盈率1", "市盈率2")
                    and "PE" not in df.columns
                ):
                    df["PE"] = df[c]
                if lc in ("pb", "市净率") and "PB" not in df.columns:
                    df["PB"] = df[c]
            return df

        return with_retry(reader, retries=self.data_retry)

    def get_history(self, symbol: str, start, end):
        df = self._load_price(symbol)
        return df[(df.index >= pd.Timestamp(start)) & (df.index <= pd.Timestamp(end))]

    def get_price_on(self, symbol: str, date, field="Close"):
        df = self._load_price(symbol)
        try:
            v = df.loc[pd.Timestamp(date)][field]
            return None if pd.isna(v) else float(v)
        except KeyError:
            return None

    def get_factor_on(self, symbol: str, date, factor_name: str):
        vf = self._load_valuation(symbol)
        if vf is None:
            return None
        for cand in [
            factor_name,
            factor_name.upper(),
            factor_name.lower(),
            "PE" if factor_name.upper() == "PE" else factor_name,
        ]:
            if cand in vf.columns:
                try:
                    v = vf.loc[pd.Timestamp(date)][cand]
                    return None if pd.isna(v) else float(v)
                except KeyError:
                    continue
        return None

    def get_factor_window(
        self, symbol: str, end_date, factor_name: str, lookback_days: int
    ):
        vf = self._load_valuation(symbol)
        if vf is None or vf.empty:
            return None
        end = pd.Timestamp(end_date)
        start = end - pd.Timedelta(days=lookback_days)
        df = vf.loc[(vf.index >= start) & (vf.index < end)]
        if df.empty:
            return None
        col = (
            factor_name
            if factor_name in df.columns
            else (factor_name.upper() if factor_name.upper() in df.columns else None)
        )
        if col is None:
            for cand in [
                "PE",
                "市盈率",
                "市盈率1",
                "市盈率2",
                "pe",
                "pe_ttm",
                "PB",
                "市净率",
                "pb",
            ]:
                if cand in df.columns:
                    col = cand
                    break
        if col is None:
            return None
        return df[col].dropna()

    def iter_trading_days(
        self, universe: list[str], start, end
    ) -> Iterable[pd.Timestamp]:
        sets = []
        for s in universe:
            try:
                df = self.get_history(s, start, end)
                sets.append(set(df.index))
            except Exception:
                continue
        if not sets:
            return []
        idx = (
            set.intersection(*sets)
            if self.calendar_mode.lower() == "intersection"
            else set.union(*sets)
        )
        return sorted(idx)
