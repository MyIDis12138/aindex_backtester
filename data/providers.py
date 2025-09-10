import os
from dataclasses import dataclass

import pandas as pd


@dataclass
class FetchResult:
    df: pd.DataFrame


class ProviderBase:
    name: str = "base"

    def map_symbol(self, symbol: str) -> str | None:
        return symbol

    def fetch(self, symbol: str, start: str, end: str):
        raise NotImplementedError

    def available(self) -> bool:
        return True


class YFProvider(ProviderBase):
    name = "yfinance"

    def __init__(self):
        try:
            import yfinance as yf  # noqa

            self._ok = True
        except Exception:
            self._ok = False

    def available(self) -> bool:
        return self._ok

    def map_symbol(self, symbol: str) -> str | None:
        if symbol.endswith(".SH"):
            return symbol.replace(".SH", ".SS")
        if symbol.endswith(".SZ"):
            return symbol.replace(".SZ", ".SZ")
        return symbol

    def fetch(self, symbol: str, start: str, end: str):
        if not self._ok:
            return None
        import yfinance as yf

        s = self.map_symbol(symbol)
        try:
            df = yf.download(s, start=start, end=end, interval="1d", progress=False)
            if df is None or df.empty:
                return None
            df = df.reset_index()
            if "Datetime" in df.columns and "Date" not in df.columns:
                df = df.rename(columns={"Datetime": "Date"})
            lower = {c.lower(): c for c in df.columns}
            ren = {}
            for k in ["open", "high", "low", "close"]:
                if k in lower:
                    ren[lower[k]] = k.capitalize()
            df = df.rename(columns=ren)
            df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
            return FetchResult(df=df)
        except Exception:
            return None


class TushareProvider(ProviderBase):
    name = "tushare"

    def __init__(self):
        token = os.environ.get("TUSHARE_TOKEN", None)
        try:
            import tushare as ts  # noqa

            self._ok = True
        except Exception:
            self._ok = False
            token = None
        self._token = token

    def available(self) -> bool:
        return self._ok and self._token

    def fetch(self, symbol: str, start: str, end: str):
        if not self.available():
            return None
        import tushare as ts

        pro = ts.pro_api(self._token)
        try:
            df = pro.index_daily(
                ts_code=symbol,
                start_date=start.replace("-", ""),
                end_date=end.replace("-", ""),
            )
            if df is None or df.empty:
                return None
            df["Date"] = pd.to_datetime(df["trade_date"]).sort_values()
            df = df.rename(
                columns={"open": "Open", "high": "High", "low": "Low", "close": "Close"}
            )
            return FetchResult(df=df)
        except Exception:
            return None


class AkShareProvider(ProviderBase):
    name = "akshare"

    def __init__(self):
        try:
            import akshare as ak  # noqa

            self._ok = True
        except Exception:
            self._ok = False

    def available(self) -> bool:
        return self._ok

    def _variants(self, symbol: str):
        out = [symbol]
        if "." in symbol:
            code, exch = symbol.split(".")
            prefix = "sh" if exch.upper() == "SH" else "sz"
            out += [code, prefix + code, prefix.upper() + code]
        return list(dict.fromkeys(out))

    def fetch(self, symbol: str, start: str, end: str):
        if not self._ok:
            return None
        import akshare as ak
        import pandas as pd

        for v in self._variants(symbol):
            try:
                df = ak.index_zh_a_hist(
                    symbol=v,
                    period="daily",
                    start_date=start.replace("-", ""),
                    end_date=end.replace("-", ""),
                )
                if df is not None and not df.empty:
                    df = df.rename(
                        columns={
                            "日期": "Date",
                            "开盘": "Open",
                            "最高": "High",
                            "最低": "Low",
                            "收盘": "Close",
                            "date": "Date",
                            "open": "Open",
                            "high": "High",
                            "low": "Low",
                            "close": "Close",
                        }
                    )
                    if "Date" not in df.columns:
                        continue
                    df["Date"] = pd.to_datetime(df["Date"]).sort_values()
                    df = df.drop_duplicates("Date")
                    return FetchResult(df=df)
            except Exception:
                pass
        for v in self._variants(symbol):
            try:
                df = ak.stock_zh_index_daily(symbol=v)
                if df is not None and not df.empty:
                    df = df.rename(
                        columns={
                            "date": "Date",
                            "open": "Open",
                            "high": "High",
                            "low": "Low",
                            "close": "Close",
                        }
                    )
                    df["Date"] = pd.to_datetime(df["Date"])
                    df = df[
                        (df["Date"] >= pd.to_datetime(start))
                        & (df["Date"] <= pd.to_datetime(end))
                    ]
                    return FetchResult(df=df.sort_values("Date"))
            except Exception:
                pass
        return None


class ValuationProviderBase(ProviderBase):
    def fetch_val(self, symbol: str, start: str, end: str):
        raise NotImplementedError


class TushareValuationProvider(ValuationProviderBase):
    name = "tushare_valuation"

    def __init__(self):
        token = os.environ.get("TUSHARE_TOKEN", None)
        try:
            import tushare as ts  # noqa

            self._ok = True
        except Exception:
            self._ok = False
            token = None
        self._token = token

    def available(self) -> bool:
        return self._ok and self._token

    def fetch_val(self, symbol: str, start: str, end: str):
        if not self.available():
            return None
        import pandas as pd
        import tushare as ts

        pro = ts.pro_api(self._token)
        try:
            df = pro.index_dailybasic(
                ts_code=symbol,
                start_date=start.replace("-", ""),
                end_date=end.replace("-", ""),
            )
            if df is None or df.empty:
                return None
            df["Date"] = pd.to_datetime(df["trade_date"]).sort_values()
            if "PE" not in df.columns and "pe" in df.columns:
                df["PE"] = df["pe"]
            if "PE" not in df.columns and "pe_ttm" in df.columns:
                df["PE"] = df["pe_ttm"]
            if "PB" not in df.columns and "pb" in df.columns:
                df["PB"] = df["pb"]
            return df
        except Exception:
            return None


class AkShareCSIndexValuationProvider(ValuationProviderBase):
    name = "akshare_csindex_valuation"

    def __init__(self, prefer_col: str = "市盈率1"):
        self.prefer_col = prefer_col
        try:
            import akshare as ak  # noqa

            self._ak = ak
            self._ok = True
        except Exception:
            self._ak = None
            self._ok = False

    def available(self) -> bool:
        return bool(self._ok)

    @staticmethod
    def _six_code(ts_symbol: str) -> str:
        return ts_symbol.split(".")[0] if "." in ts_symbol else ts_symbol

    def fetch_val(self, symbol: str, start: str, end: str):
        if not self.available():
            return None
        import pandas as pd

        code = self._six_code(symbol)
        try:
            df = self._ak.stock_zh_index_value_csindex(symbol=code)
        except Exception:
            return None
        if df is None or df.empty:
            return None
        cols = list(df.columns)
        if "日期" in cols and "Date" not in cols:
            df = df.rename(columns={"日期": "Date"})
        if "Date" not in df.columns:
            return None
        if "PE" not in df.columns:
            if "市盈率1" in cols:
                df["PE"] = df["市盈率1"]
            elif "市盈率2" in cols:
                df["PE"] = df["市盈率2"]
        if "PB" not in df.columns and "市净率" in cols:
            df["PB"] = df["市净率"]
        df["Date"] = pd.to_datetime(df["Date"])
        s, e = pd.to_datetime(start), pd.to_datetime(end)
        df = df[(df["Date"] >= s) & (df["Date"] <= e)]
        return df.sort_values("Date")


def build_providers(priority: list[str] | None = None) -> list[ProviderBase]:
    priority = priority or ["tushare", "akshare", "yfinance"]
    out = []
    for n in priority:
        if n == "tushare":
            p = TushareProvider()
            if p.available():
                out.append(p)
        elif n == "akshare":
            p = AkShareProvider()
            if p.available():
                out.append(p)
        elif n == "yfinance":
            p = YFProvider()
            if p.available():
                out.append(p)
    return out


def build_val_providers(
    priority: list[str] | None = None,
) -> list[ValuationProviderBase]:
    priority = priority or ["tushare_valuation", "akshare_csindex_valuation"]
    out = []
    for n in priority:
        if n == "tushare_valuation":
            p = TushareValuationProvider()
            if p.available():
                out.append(p)
        elif n == "akshare_csindex_valuation":
            p = AkShareCSIndexValuationProvider()
            if p.available():
                out.append(p)
    return out
