from datetime import date, datetime, timedelta


def last_weekday(d: date) -> date:
    wd = d.weekday()
    if wd == 5:
        return d - timedelta(days=1)
    if wd == 6:
        return d - timedelta(days=2)
    return d


def clip_to_today(end_str: str) -> str:
    try:
        target = datetime.strptime(end_str, "%Y-%m-%d").date()
        today = last_weekday(date.today())
        return today.strftime("%Y-%m-%d") if target > today else end_str
    except Exception:
        return end_str
