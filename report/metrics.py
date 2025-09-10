import numpy as np
import pandas as pd


def _to_series(net_values):
    s = pd.Series(net_values)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def cumulative_return(nav_series: pd.Series) -> float:
    return float(nav_series.iloc[-1] / nav_series.iloc[0] - 1.0)


def annualized_return(nav_series: pd.Series, trading_days_per_year=252) -> float:
    s = _to_series(nav_series)
    n = len(s)
    if n <= 1:
        return 0.0
    total = s.iloc[-1] / s.iloc[0]
    years = n / trading_days_per_year
    return float(total ** (1 / years) - 1)


def volatility(nav_series: pd.Series, trading_days_per_year=252) -> float:
    s = _to_series(nav_series).pct_change().dropna()
    return 0.0 if len(s) == 0 else float(s.std(ddof=1) * np.sqrt(trading_days_per_year))


def sharpe(nav_series: pd.Series, rf=0.0, trading_days_per_year=252) -> float:
    vol = volatility(nav_series, trading_days_per_year)
    if vol == 0:
        return 0.0
    return float((annualized_return(nav_series, trading_days_per_year) - rf) / vol)


def drawdown_series(nav_series: pd.Series) -> pd.Series:
    s = _to_series(nav_series)
    peak = s.cummax()
    return s / peak - 1.0


def max_drawdown(nav_series: pd.Series) -> float:
    return float(drawdown_series(nav_series).min())


def calmar(nav_series: pd.Series) -> float:
    md = abs(max_drawdown(nav_series))
    return 0.0 if md == 0 else float(annualized_return(nav_series) / md)


def summarize(nav_series: pd.Series) -> dict:
    return {
        "cumulative_return": cumulative_return(nav_series),
        "annualized_return": annualized_return(nav_series),
        "volatility": volatility(nav_series),
        "sharpe": sharpe(nav_series),
        "max_drawdown": max_drawdown(nav_series),
        "calmar": calmar(nav_series),
    }
