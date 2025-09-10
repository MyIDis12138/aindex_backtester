from dataclasses import dataclass, field

import pandas as pd

from engine.broker import Broker
from report.metrics import summarize
from utils.dates import is_month_first_trading_day


@dataclass
class Backtester:
    cfg: object
    data_portal: object
    broker: Broker
    strategy: object
    universe: list[str]
    logs: list[dict] = field(default_factory=list)
    nav: dict[pd.Timestamp, float] = field(default_factory=dict)
    flows: dict[pd.Timestamp, float] = field(default_factory=dict)
    trade_log: list[dict] = field(default_factory=list)

    def _price_getter(self, date):
        def get(sym):
            return self.data_portal.get_price_on(sym, date, field="Close")

        return get

    def run(self):
        self.broker.set_cash(self.cfg.INIT_CASH)
        trading_days = self.data_portal.iter_trading_days(
            self.universe, self.cfg.START_DATE, self.cfg.END_DATE
        )
        trading_days = sorted([pd.Timestamp(d) for d in trading_days])
        if len(trading_days) == 0:
            raise ValueError("No trading days in range.")
        day0 = trading_days[0]
        state0 = self.broker.snapshot(lambda s: None)
        init_orders = self.strategy.on_start(day0, state0, self.data_portal, self.cfg)
        self.broker.submit_orders(init_orders)
        for d in trading_days:
            fills = self.broker.on_open_execute(d, self.universe)
            for f in fills:
                self.trade_log.append(
                    {
                        "date": str(pd.Timestamp(d).date()),
                        "symbol": f.symbol,
                        "side": f.side,
                        "price": f.price,
                        "qty": f.qty,
                        "notional": f.notional,
                        "amount_cash": f.amount,
                        "cost_basis": f.cost_basis,
                        "realized_pnl": (f.price * f.qty - f.cost_basis)
                        if f.side == "SELL"
                        else 0.0,
                    }
                )
            if is_month_first_trading_day(d, trading_days):
                self.broker.inject_cash(self.cfg.MONTHLY_CASH_INFLOW)
                self.flows[pd.Timestamp(d)] = self.flows.get(
                    pd.Timestamp(d), 0.0
                ) + float(self.cfg.MONTHLY_CASH_INFLOW)
            equity = self.broker.state.equity(self._price_getter(d))
            self.nav[pd.Timestamp(d)] = equity
            snap = self.broker.snapshot(
                lambda s, d=d: self.data_portal.get_price_on(s, d, field="Close")
            )
            orders = self.strategy.on_bar(d, snap, self.data_portal, self.cfg)
            self.broker.submit_orders(orders)
            self.logs.append(
                {
                    "date": str(d.date()),
                    "equity": equity,
                    "cash": self.broker.state.cash,
                    "positions": snap["positions"],
                }
            )
        nav_series = pd.Series(self.nav).sort_index()
        report = summarize(nav_series)
        return nav_series, report, self.logs
