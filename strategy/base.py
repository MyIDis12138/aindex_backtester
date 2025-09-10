from engine.order import Order


class StrategyBase:
    def on_start(self, date, state, data, cfg) -> list[Order]:
        return []

    def on_month_start(self, date, state, data, cfg) -> list[Order]:
        return []

    def on_bar(self, date, state, data, cfg) -> list[Order]:
        return []
