import pandas as pd

from engine.order import Order
from strategy.base import StrategyBase


class ThresholdRebalance(StrategyBase):
    def __init__(self):
        self.initiated = False

    def _last_close(self, data_portal, symbol, date):
        hist = data_portal.get_history(symbol, start="1900-01-01", end=date)
        hist = hist[hist.index < pd.Timestamp(date)]
        if len(hist) == 0:
            return None
        return float(hist.iloc[-1]["Close"])

    def on_start(self, date, state, data_portal, cfg) -> list[Order]:
        if self.initiated:
            return []
        self.initiated = True
        orders = []
        alloc_cash = state["cash"] * cfg.INIT_BUILD_RATIO
        if alloc_cash <= 0 or len(cfg.UNIVERSE) == 0:
            return []
        per = alloc_cash / len(cfg.UNIVERSE)
        for sym in cfg.UNIVERSE:
            orders.append(Order(date=date, symbol=sym, side="BUY", cash_amount=per))
        return orders

    def on_month_start(self, date, state, data_portal, cfg) -> list[Order]:
        return []

    def on_bar(self, date, state, data_portal, cfg) -> list[Order]:
        orders = []
        available_cash = state["cash"]
        buy_chunk = max(0.0, available_cash * cfg.TRADE_CHUNK_CASH_PCT)
        reentry_cash = max(
            0.0, available_cash * getattr(cfg, "REENTRY_MIN_BUY_CASH_PCT", 0.10)
        )
        symbols = list(state["positions"].keys())
        if getattr(cfg, "REENTRY_MODE", "off") == "pe_band" and getattr(
            cfg, "USE_VALUATION", False
        ):
            for sym in getattr(cfg, "UNIVERSE", []):
                if sym not in symbols and reentry_cash > 0:
                    pe_now = data_portal.get_factor_on(sym, date, "PE")
                    window = data_portal.get_factor_window(
                        sym, date, "PE", getattr(cfg, "REENTRY_LOOKBACK_DAYS", 2520)
                    )
                    if pe_now is not None and window is not None and len(window) > 30:
                        pct = float((window <= pe_now).mean())
                        if pct <= getattr(cfg, "REENTRY_SAFE_PCTL", 0.30):
                            orders.append(
                                Order(
                                    date=date,
                                    symbol=sym,
                                    side="BUY",
                                    cash_amount=reentry_cash,
                                )
                            )
        for sym, pos in state["positions"].items():
            last_close = self._last_close(data_portal, sym, date)
            if last_close is None or pos["avg_cost"] <= 0:
                continue
            pnl = (last_close - pos["avg_cost"]) / pos["avg_cost"]
            if pnl >= cfg.DAILY_REBAL_THRESHOLD_UP:
                pos_val = pos["qty"] * last_close
                sell_fraction = min(
                    getattr(cfg, "SELL_CHUNK_POS_PCT", 0.10),
                    getattr(cfg, "MAX_SELL_POS_PCT_PER_TRADE", 0.25),
                )
                sell_notional = pos_val * sell_fraction
                if sell_notional >= getattr(cfg, "MIN_SELL_NOTIONAL", 1e-6):
                    orders.append(
                        Order(
                            date=date,
                            symbol=sym,
                            side="SELL",
                            cash_amount=sell_notional,
                        )
                    )
            elif pnl <= cfg.DAILY_REBAL_THRESHOLD_DOWN:
                if buy_chunk > 0:
                    orders.append(
                        Order(date=date, symbol=sym, side="BUY", cash_amount=buy_chunk)
                    )
        return orders
