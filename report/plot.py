import matplotlib.pyplot as plt
import pandas as pd


def plot_nav(nav_series, outfile: str):
    s = pd.Series(nav_series).sort_index()
    fig = plt.figure()
    s.plot()
    plt.title("Net Asset Value")
    plt.xlabel("Date")
    plt.ylabel("Equity")
    fig.savefig(outfile, bbox_inches="tight")
    plt.close(fig)


def plot_drawdown(nav_series, outfile: str):
    s = pd.Series(nav_series).sort_index()
    peak = s.cummax()
    dd = s / peak - 1.0
    fig = plt.figure()
    dd.plot()
    plt.title("Drawdown")
    plt.xlabel("Date")
    plt.ylabel("Drawdown")
    fig.savefig(outfile, bbox_inches="tight")
    plt.close(fig)


def plot_cash_ratio(daily_log_df, outfile: str):
    import numpy as np

    s_eq = pd.to_numeric(daily_log_df["equity"], errors="coerce")
    s_cash = pd.to_numeric(daily_log_df["cash"], errors="coerce")
    cr = (s_cash / s_eq).replace([np.inf, -np.inf], pd.NA).fillna(0)
    fig = plt.figure()
    cr.plot()
    plt.title("Cash Ratio (Cash / Equity)")
    plt.xlabel("Index")
    plt.ylabel("Cash Ratio")
    fig.savefig(outfile, bbox_inches="tight")
    plt.close(fig)
