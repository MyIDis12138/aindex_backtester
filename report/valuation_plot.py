from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def plot_pe_band(pe_series: pd.Series, title: str, out_png: str):
    s = pd.Series(pe_series).dropna().sort_index()
    if s.empty:
        return None
    q20, q30, q50, q70, q80 = s.quantile([0.2, 0.3, 0.5, 0.7, 0.8])
    mu, sigma = s.mean(), s.std(ddof=1)
    fig = plt.figure(figsize=(8, 4))
    s.plot(linewidth=1.2)
    for y, lab in [
        (q20, "P20"),
        (q30, "P30"),
        (q50, "Median"),
        (q70, "P70"),
        (q80, "P80"),
    ]:
        plt.axhline(y, linestyle="--", linewidth=0.9)
        plt.text(s.index[0], y, f" {lab}:{y:.2f}", va="bottom")
    for y, lab in [(mu, "Mean"), (mu + sigma, "Mean+1σ"), (mu - sigma, "Mean-1σ")]:
        plt.axhline(y, linestyle=":", linewidth=0.8)
        plt.text(s.index[0], y, f" {lab}:{y:.2f}", va="bottom")
    plt.fill_between(s.index, s.min(), q30, alpha=0.1)
    plt.title(title)
    plt.ylabel("PE (TTM)")
    plt.tight_layout()
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)
    return out_png
