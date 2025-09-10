from dataclasses import dataclass, field

from .account import AccountState, Position
from .order import Order


@dataclass
class Fill:
    date: object
    symbol: str
    side: str
    price: float
    qty: float
    amount: float
    notional: float = 0.0
    cost_basis: float = 0.0


@dataclass
class Broker:
    data_portal: object
    slippage_bps: float = 0.0
    fee_bps: float = 0.0
    state: AccountState = field(default_factory=lambda: AccountState(cash=0.0))
    pending_orders: list[Order] = field(default_factory=list)

    def set_cash(self, cash: float):
        self.state.cash = cash

    def inject_cash(self, amount: float):
        self.state.cash += amount

    def submit_orders(self, orders: list[Order]):
        self.pending_orders.extend(orders)

    def _apply_costs(self, price: float) -> float:
        return price * (1 + self.slippage_bps / 10000.0)

    def _fee_amount(self, gross: float) -> float:
        return abs(gross) * self.fee_bps / 10000.0

    def on_open_execute(self, date, symbols_today: list[str]) -> list[Fill]:
        fills: list[Fill] = []
        remaining: list[Order] = []
        for od in self.pending_orders:
            if od.symbol not in symbols_today:
                remaining.append(od)
                continue
            open_px = self.data_portal.get_price_on(od.symbol, date, field="Open")
            if open_px is None or open_px <= 0:
                remaining.append(od)
                continue
            px = self._apply_costs(open_px)
            if od.side == "BUY":
                buy_cash = min(self.state.available_cash(), max(0.0, od.cash_amount))
                if buy_cash <= 0:
                    continue
                qty = buy_cash / px
                fee = self._fee_amount(buy_cash)
                total = buy_cash + fee
                if total > self.state.cash and px > 0:
                    qty = (self.state.cash) / (px * (1 + self.fee_bps / 10000.0))
                    buy_cash = qty * px
                    fee = self._fee_amount(buy_cash)
                    total = buy_cash + fee
                pos = self.state.positions.get(od.symbol, Position())
                new_qty = pos.qty + qty
                new_cost = (
                    (pos.avg_cost * pos.qty + px * qty) / new_qty
                    if new_qty > 0
                    else 0.0
                )
                self.state.positions[od.symbol] = Position(
                    qty=new_qty, avg_cost=new_cost
                )
                self.state.cash -= total
                fills.append(
                    Fill(
                        date,
                        od.symbol,
                        "BUY",
                        px,
                        qty,
                        total,
                        notional=qty * px,
                        cost_basis=0.0,
                    )
                )
            else:
                pos = self.state.positions.get(od.symbol, Position())
                if pos.qty <= 0:
                    continue
                qty = min(pos.qty, (od.cash_amount / px) if px > 0 else 0.0)
                if qty <= 0:
                    continue
                gross = qty * px
                fee = self._fee_amount(gross)
                net = gross - fee
                self.state.positions[od.symbol] = Position(
                    qty=pos.qty - qty,
                    avg_cost=pos.avg_cost if pos.qty - qty > 0 else 0.0,
                )
                self.state.cash += net
                fills.append(
                    Fill(
                        date,
                        od.symbol,
                        "SELL",
                        px,
                        qty,
                        gross,
                        notional=gross,
                        cost_basis=pos.avg_cost * qty,
                    )
                )
        self.pending_orders = remaining
        return fills

    def snapshot(self, price_getter) -> dict:
        pos = {
            sym: {"qty": p.qty, "avg_cost": p.avg_cost}
            for sym, p in self.state.positions.items()
            if p.qty != 0
        }
        return {"cash": self.state.cash, "positions": pos}
