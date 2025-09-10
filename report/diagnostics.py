import pandas as pd


def compute_diagnostics(daily_log: pd.DataFrame, trade_log: pd.DataFrame):
    out = {}
    s_eq = pd.to_numeric(
        daily_log.get("equity", pd.Series(dtype=float)), errors="coerce"
    )
    s_cash = pd.to_numeric(
        daily_log.get("cash", pd.Series(dtype=float)), errors="coerce"
    )
    cr = (s_cash / s_eq).clip(lower=0, upper=10)
    out["cash_ratio_avg"] = float(cr.mean()) if len(cr) else 0.0
    out["cash_ratio_median"] = float(cr.median()) if len(cr) else 0.0
    out["cash_ratio_max"] = float(cr.max()) if len(cr) else 0.0

    def _pos_count(x):
        try:
            return str(x).count("'qty':")
        except Exception:
            return 0

    pc = (
        daily_log.get("positions", pd.Series(dtype=object)).apply(_pos_count)
        if "positions" in daily_log
        else pd.Series(dtype=int)
    )
    out["positions_count_avg"], out["positions_count_median"] = (
        float(pc.mean()) if len(pc) else 0.0,
        float(pc.median()) if len(pc) else 0.0,
    )
    if trade_log is not None and not trade_log.empty:
        tl = trade_log.copy()
        tl["notional"] = pd.to_numeric(tl.get("notional", 0.0), errors="coerce").abs()
        tl["realized_pnl"] = pd.to_numeric(tl.get("realized_pnl", 0.0), errors="coerce")
        out["trades_total"] = int(len(tl))
        out["trades_buy"] = int((tl.get("side", "") == "BUY").sum())
        sells = tl[tl.get("side", "") == "SELL"]
        out["trades_sell"] = int(len(sells))
        if len(sells) > 0:
            out["win_rate_sells"] = float((sells["realized_pnl"] > 0).mean())
            out["avg_pnl_per_sell"] = float(sells["realized_pnl"].mean())
            valid = sells["notional"] > 0
            if valid.any():
                out["avg_pnl_per_notional_sell"] = float(
                    (
                        sells.loc[valid, "realized_pnl"] / sells.loc[valid, "notional"]
                    ).mean()
                )
        total_notional = float(tl["notional"].sum())
        mean_eq = float(s_eq.mean()) if len(s_eq) else 0.0
        out["turnover_total_over_mean_equity"] = (
            float(total_notional / mean_eq) if mean_eq > 0 else 0.0
        )
    else:
        out.update(
            {
                "trades_total": 0,
                "trades_buy": 0,
                "trades_sell": 0,
                "win_rate_sells": 0.0,
                "avg_pnl_per_sell": 0.0,
                "avg_pnl_per_notional_sell": 0.0,
                "turnover_total_over_mean_equity": 0.0,
            }
        )
    return out
