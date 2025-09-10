from pathlib import Path


def _fmt_float(v):
    try:
        return f"{v:.6f}"
    except Exception:
        return str(v)


def write_markdown(
    report: dict,
    nav_png: str,
    dd_png: str,
    out_md: str,
    config_dict: dict,
    extra_charts=None,
    diagnostics: dict = None,
):
    p = Path(out_md)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Backtest Report\n",
        "## Summary Metrics\n",
        "| Metric | Value |",
        "|---|---:|",
    ]
    for k, v in report.items():
        lines.append(f"| {k} | {_fmt_float(v)} |")
    lines += [
        "\n## Charts\n",
        f"![NAV]({Path(nav_png).name})",
        f"![Drawdown]({Path(dd_png).name})\n",
    ]
    if extra_charts:
        for ch in extra_charts:
            lines.append(f"![{Path(ch).stem}]({Path(ch).name})")
            lines.append("")
    if diagnostics:
        lines += ["## Diagnostics\n", "| Stat | Value |", "|---|---:|"]
        for k, v in diagnostics.items():
            lines.append(f"| {k} | {_fmt_float(v)} |")
            lines.append("")
    lines += ["## Config Snapshot\n", "| Key | Value |", "|---|---|"]
    for ck, cv in sorted(config_dict.items()):
        lines.append(f"| `{ck}` | {cv} |")
    p.write_text("\n".join(lines), encoding="utf-8")
