import pandas as pd


def is_month_first_trading_day(date: pd.Timestamp, trading_calendar) -> bool:
    date = pd.Timestamp(date)
    month_days = [
        d for d in trading_calendar if d.year == date.year and d.month == date.month
    ]
    return len(month_days) > 0 and month_days[0] == date
