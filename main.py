import os

import pandas as pd

import config as cfg
from backtest.loop import Backtester
from data.cache_utils import cache_has_data_in_range, latest_cached_date
from data.data_portal import DataPortal
from data.updater import bulk_update, bulk_update_valuation
from engine.broker import Broker
from report.diagnostics import compute_diagnostics
from report.metrics_cashflow import money_weighted_return, time_weighted_return
from report.plot import plot_cash_ratio, plot_drawdown, plot_nav
from report.writer import write_markdown
from strategies.threshold_rebalance import ThresholdRebalance
from utils.date_rules import clip_to_today
from utils.logger import get_logger

logger = get_logger("aindex")


def ensure_cache_dir():
    if getattr(cfg, "DATA_SOURCE", "auto") == "files":
        data_dir = os.path.abspath(getattr(cfg, "REAL_DATA_DIR", "./datafiles"))
    else:
        data_dir = os.path.join(os.path.dirname(__file__), "datafiles")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def run():
    if getattr(cfg, "AUTO_ALIGN_END_TO_TODAY", True):
        cfg.END_DATE = clip_to_today(cfg.END_DATE)
    data_dir = ensure_cache_dir()
    if getattr(cfg, "AUTO_UPDATE", True):
        bulk_update(
            data_dir,
            cfg.UNIVERSE,
            cfg.START_DATE,
            cfg.END_DATE,
            getattr(cfg, "PROVIDERS", ["tushare", "akshare", "yfinance"]),
            logger=logger,
        )
        if getattr(cfg, "FETCH_VALUATION", True):
            bulk_update_valuation(
                data_dir, cfg.UNIVERSE, cfg.START_DATE, cfg.END_DATE, logger=logger
            )
    any_ok = any(
        cache_has_data_in_range(data_dir, s, cfg.START_DATE, cfg.END_DATE)
        for s in cfg.UNIVERSE
    )
    if not any_ok and getattr(cfg, "CLIP_END_TO_AVAILABLE", True):
        latests = [latest_cached_date(data_dir, s) for s in cfg.UNIVERSE]
        latests = [d for d in latests if d is not None]
        if latests:
            latest = max(latests)
            cfg.END_DATE = latest.strftime("%Y-%m-%d")
            logger.info(f"Clipped END_DATE to available cache: {cfg.END_DATE}")
            any_ok = any(
                cache_has_data_in_range(data_dir, s, cfg.START_DATE, cfg.END_DATE)
                for s in cfg.UNIVERSE
            )
    if not any_ok:
        raise RuntimeError(
            "No usable real data in cache after live update. Check providers/credentials/symbol mapping."
        )
    dp = DataPortal(
        data_dir=data_dir,
        calendar_mode=getattr(cfg, "CALENDAR_MODE", "union"),
        data_retry=getattr(cfg, "DATA_RETRY", 3),
    )
    broker = Broker(data_portal=dp, slippage_bps=cfg.SLIPPAGE_BPS, fee_bps=cfg.FEE_BPS)
    strat = ThresholdRebalance()
    bt = Backtester(
        cfg=cfg, data_portal=dp, broker=broker, strategy=strat, universe=cfg.UNIVERSE
    )
    nav, report, logs = bt.run()
    flows = bt.flows
    trades = bt.trade_log
    out_dir = os.path.join(os.path.dirname(__file__), "outputs")
    os.makedirs(out_dir, exist_ok=True)
    pd.Series(nav).sort_index().to_csv(os.path.join(out_dir, "nav.csv"), header=False)
    dl = pd.DataFrame(logs)
    dl.to_csv(os.path.join(out_dir, "daily_log.csv"), index=False)
    pd.DataFrame(
        [{"date": str(k), "flow": v} for k, v in sorted(flows.items())]
    ).to_csv(os.path.join(out_dir, "flows.csv"), index=False)
    pd.DataFrame(trades).to_csv(os.path.join(out_dir, "trades.csv"), index=False)
    try:
        report["time_weighted_return"] = time_weighted_return(nav, flows)
        report["money_weighted_return_xirr"] = money_weighted_return(nav, flows)
    except Exception as e:
        report["twr_mwr_error"] = str(e)
    try:
        diagnostics = compute_diagnostics(dl, pd.DataFrame(trades))
    except Exception as e:
        diagnostics = {"error": str(e)}
    nav_png = os.path.join(out_dir, "nav.png")
    dd_png = os.path.join(out_dir, "drawdown.png")
    plot_nav(nav, nav_png)
    plot_drawdown(nav, dd_png)
    extra = []
    cr_png = os.path.join(out_dir, "cash_ratio.png")
    try:
        plot_cash_ratio(dl, cr_png)
        extra.append(cr_png)
    except Exception:
        pass
    if getattr(cfg, "USE_VALUATION", False):
        for sym in cfg.UNIVERSE:
            val_path = os.path.join(data_dir, f"{sym}_valuation.csv")
            if os.path.exists(val_path):
                val = pd.read_csv(val_path, parse_dates=["Date"]).sort_values("Date")
                if "PE" in val.columns and not val["PE"].dropna().empty:
                    end = pd.to_datetime(cfg.END_DATE)
                    start = end - pd.Timedelta(
                        days=getattr(cfg, "REENTRY_LOOKBACK_DAYS", 2520)
                    )
                    sub = val[(val["Date"] >= start) & (val["Date"] <= end)]
                    if not sub.empty:
                        from report.valuation_plot import plot_pe_band

                        pe_series = pd.Series(
                            sub["PE"].values, index=sub["Date"].values
                        )
                        pe_png = os.path.join(out_dir, f"pe_band_{sym}.png")
                        if plot_pe_band(pe_series, f"{sym} PE TTM (History)", pe_png):
                            extra.append(pe_png)
    cfg_snapshot = {k: getattr(cfg, k) for k in dir(cfg) if k.isupper()}
    md_path = os.path.join(out_dir, "report.md")
    write_markdown(
        report,
        nav_png,
        dd_png,
        md_path,
        cfg_snapshot,
        extra_charts=extra,
        diagnostics=diagnostics,
    )
    logger.info("Backtest report: %s", report)
    print("Backtest report:", report)


if __name__ == "__main__":
    run()
