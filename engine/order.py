from dataclasses import dataclass


@dataclass
class Order:
    date: object
    symbol: str
    side: str
    cash_amount: float
