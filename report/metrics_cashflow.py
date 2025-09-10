import numpy as np
import pandas as pd


def to_series(nav: dict) -> pd.Series:
    s = pd.Series(nav).sort_index()
    s.index = pd.to_datetime(s.index)
    return s


def to_flow_series(flows: dict) -> pd.Series:
    if not flows:
        return pd.Series(dtype=float)
    s = pd.Series(flows).sort_index()
    s.index = pd.to_datetime(s.index)
    return s


def time_weighted_return(nav: dict, flows: dict) -> float:
    nav_s, flow_s = to_series(nav), to_flow_series(flows)
    if nav_s.empty:
        return 0.0
    idx = nav_s.index
    flow_dates = [d for d in flow_s.index if d in idx]
    if not flow_dates:
        return float(nav_s.iloc[-1] / nav_s.iloc[0] - 1.0)
    boundaries = [idx[0]] + flow_dates + [idx[-1]]
    prod = 1.0
    for i in range(len(boundaries) - 1):
        seg = nav_s.loc[boundaries[i] : boundaries[i + 1]]
        if len(seg) < 2:
            continue
        prod *= 1.0 + float(seg.iloc[-1] / seg.iloc[0] - 1.0)
    return float(prod - 1.0)


def _xnpv(rate, cashflows):
    if rate <= -1.0:
        return np.inf
    t0 = cashflows[0][0]
    return sum(cf / ((1 + rate) ** ((d - t0).days / 365.0)) for d, cf in cashflows)


def xirr(cashflows):
    lo, hi = -0.9999, 10.0
    f_lo, f_hi = _xnpv(lo, cashflows), _xnpv(hi, cashflows)
    it = 0
    while f_lo * f_hi > 0 and it < 50:
        hi *= 2
        f_hi = _xnpv(hi, cashflows)
        it += 1
    if f_lo * f_hi > 0:
        return np.nan
    for _ in range(100):
        mid = (lo + hi) / 2.0
        f_mid = _xnpv(mid, cashflows)
        if abs(f_mid) < 1e-8:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return mid


def money_weighted_return(nav: dict, flows: dict) -> float:
    nav_s, flow_s = to_series(nav), to_flow_series(flows)
    if nav_s.empty:
        return 0.0
    cf = [(nav_s.index[0].to_pydatetime(), -float(nav_s.iloc[0]))]
    for d, v in flow_s.items():
        cf.append((pd.Timestamp(d).to_pydatetime(), float(v)))
    cf.append((nav_s.index[-1].to_pydatetime(), float(nav_s.iloc[-1])))
    return float(xirr(cf))
