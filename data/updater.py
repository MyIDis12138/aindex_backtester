import os
from datetime import datetime

import pandas as pd

from .providers import build_providers, build_val_providers


def _read_existing(path: str) -> pd.DataFrame | None:
    if not os.path.exists(path):
        return None
    if path.lower().endswith(".csv"):
        df = pd.read_csv(path, parse_dates=["Date"])
    else:
        df = pd.read_parquet(path)
    return df.sort_values("Date").drop_duplicates("Date")


def _write_csv(path: str, df: pd.DataFrame):
    df = df.sort_values("Date").drop_duplicates("Date")
    df.to_csv(path, index=False)


def _merge_union_cols(
    existing: pd.DataFrame | None, incoming: pd.DataFrame, provider_name: str
) -> pd.DataFrame:
    incoming = incoming.copy()
    if "Date" not in incoming.columns:
        raise ValueError("Incoming dataframe must contain 'Date'")
    incoming["Date"] = pd.to_datetime(incoming["Date"])
    if existing is None or existing.empty:
        out = incoming
    else:
        cols = list(
            dict.fromkeys(["Date"] + list(existing.columns) + list(incoming.columns))
        )
        ex = existing.reindex(columns=cols)
        inc = incoming.reindex(columns=cols)
        out = pd.concat([ex, inc], ignore_index=True)
    out["_last_update_provider"] = provider_name
    out["_last_update_time"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    return out.sort_values("Date").drop_duplicates("Date")


def update_symbol_cache(
    data_dir: str,
    symbol: str,
    start: str,
    end: str,
    providers_order: list[str],
    logger=None,
) -> str:
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, f"{symbol}.csv")
    existing = _read_existing(path)
    start_dt = pd.to_datetime(start)
    end_dt = pd.to_datetime(end)
    fetch_start = start_dt
    if existing is not None and not existing.empty:
        last_date = existing["Date"].max()
        fetch_start = max(start_dt, last_date + pd.Timedelta(days=1))
    if fetch_start <= end_dt:
        providers = build_providers(providers_order)
        fetched = None
        used = None
        for p in providers:
            try:
                res = p.fetch(
                    symbol,
                    fetch_start.strftime("%Y-%m-%d"),
                    end_dt.strftime("%Y-%m-%d"),
                )
                if res is not None and res.df is not None and not res.df.empty:
                    fetched = res.df
                    used = p.name
                    if logger:
                        logger.info(
                            f"[{symbol}] fetched {len(fetched)} rows via {p.name} from {fetch_start.date()} to {end_dt.date()}"
                        )
                    break
            except Exception as e:
                if logger:
                    logger.info(f"[{symbol}] provider {p.name} failed: {e}")
        if fetched is not None:
            merged = _merge_union_cols(
                existing, fetched, provider_name=used or "unknown"
            )
            _write_csv(path, merged)
        else:
            if logger:
                logger.info(f"[{symbol}] no provider succeeded; keep existing cache.")
    else:
        if logger and existing is not None:
            logger.info(
                f"[{symbol}] cache up-to-date to {existing['Date'].max().date()}"
            )
    return path


def bulk_update(
    data_dir: str,
    universe: list[str],
    start: str,
    end: str,
    providers_order: list[str],
    logger=None,
):
    for sym in universe:
        update_symbol_cache(data_dir, sym, start, end, providers_order, logger=logger)


def update_valuation_cache(
    data_dir: str, symbol: str, start: str, end: str, logger=None
) -> str:
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, f"{symbol}_valuation.csv")
    existing = _read_existing(path)
    start_dt = pd.to_datetime(start)
    end_dt = pd.to_datetime(end)
    fetch_start = start_dt
    if existing is not None and not existing.empty:
        last = existing["Date"].max()
        fetch_start = max(start_dt, last + pd.Timedelta(days=1))
    if fetch_start <= end_dt:
        providers = build_val_providers()
        fetched = None
        used = None
        for p in providers:
            try:
                df = p.fetch_val(
                    symbol,
                    fetch_start.strftime("%Y-%m-%d"),
                    end_dt.strftime("%Y-%m-%d"),
                )
                if df is not None and not df.empty:
                    fetched = df
                    used = p.name
                    if logger:
                        logger.info(
                            f"[{symbol}] valuation fetched {len(df)} rows via {p.name} from {fetch_start.date()} to {end_dt.date()}"
                        )
                    break
            except Exception as e:
                if logger:
                    logger.info(f"[{symbol}] valuation provider {p.name} failed: {e}")
        if fetched is not None:
            merged = _merge_union_cols(
                existing, fetched, provider_name=used or "unknown"
            )
            _write_csv(path, merged)
        else:
            if logger:
                logger.info(
                    f"[{symbol}] valuation: no provider succeeded; keep existing cache."
                )
    else:
        if logger and existing is not None:
            logger.info(
                f"[{symbol}] valuation cache up-to-date to {existing['Date'].max().date()}"
            )
    return path


def bulk_update_valuation(
    data_dir: str, universe: list[str], start: str, end: str, logger=None
):
    for sym in universe:
        update_valuation_cache(data_dir, sym, start, end, logger=logger)
