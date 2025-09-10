from dataclasses import dataclass, field


@dataclass
class Position:
    qty: float = 0.0
    avg_cost: float = 0.0

    def market_value(self, price: float) -> float:
        return self.qty * price


@dataclass
class AccountState:
    cash: float
    positions: dict[str, Position] = field(default_factory=dict)

    def equity(self, price_getter) -> float:
        total = self.cash
        for sym, pos in self.positions.items():
            px = price_getter(sym)
            if px is not None:
                total += pos.market_value(px)
        return total

    def available_cash(self) -> float:
        return self.cash
