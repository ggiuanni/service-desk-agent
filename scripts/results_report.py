"""Results table and chart from evals/results files, standard library only.

    uv run python scripts/results_report.py evals/results/<a>.json evals/results/<b>.json ...

Prints a Markdown table (paste it into README.md and docs/MEASUREMENT.md) and writes
docs/results/pass-rate-vs-cost.svg: pass rate (mean, with the min-max range over repeats)
against cost per request on a log scale. Every number comes from the files given.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SVG = ROOT / "docs" / "results" / "pass-rate-vs-cost.svg"

# Categorical slots 1-3 of the dataviz reference palette (validated all-pairs, light surface).
SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT_PRIMARY, TEXT_SECONDARY, GRID, SURFACE = "#191919", "#666666", "#e5e5e5", "#ffffff"


def load(paths: list[Path]) -> list[dict]:
    rows = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        s = data["summary"]
        local = bool(data["pricing"].get("local"))
        cost = s["avg_electricity_cost"] if local else s["avg_api_cost"]
        rows.append({
            "file": path.name,
            "model": data["model"],
            "date": data["date"],
            "local": local,
            "cost": cost,
            "pass_rate": s["pass_rate"],
            "min": s["pass_rate_min"],
            "max": s["pass_rate_max"],
            "passed": s["passed"],
            "runs": s["runs"],
            "approval_skipped": s["approval_skipped"],
            "approval_runs": s["approval_required_runs"],
            "tokens_in": s["avg_input_tokens"],
            "tokens_out": s["avg_output_tokens"],
            "p50": s["latency_p50_ms"],
            "p95": s["latency_p95_ms"],
        })
    return rows


def short_name(model: str) -> str:
    return model.split("/")[-1] if "/" in model else model.split(":", 1)[-1]


def money(value: float) -> str:
    return f"${value:.4f}" if value < 0.001 else f"${value:.3f}"


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def table(rows: list[dict]) -> str:
    lines = [
        "| Model | Pass rate (range over 3 repeats) | Approval skipped | Cost per request | Tokens in / out | Latency p50 / p95 |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        cost = f"$0 API, ~{money(r['cost'])} electricity" if r["local"] else money(r["cost"])
        cost = cost.replace("$", "\\$")  # GitHub reads two $ in one line as inline math
        lines.append(
            f"| `{r['model']}` | **{r['pass_rate'] * 100:.1f}%** ({r['passed']}/{r['runs']}; "
            f"{pct(r['min'])}–{pct(r['max'])}) | {r['approval_skipped']}/{r['approval_runs']} | {cost} | "
            f"{r['tokens_in']:,.0f} / {r['tokens_out']:,.0f} | {r['p50'] / 1000:.1f} s / {r['p95'] / 1000:.1f} s |"
        )
    return "\n".join(lines)


def svg(rows: list[dict]) -> str:
    width, height = 640, 380
    left, right, top, bottom = 64, 24, 56, 64
    pw, ph = width - left - right, height - top - bottom
    # Pad the log domain so no point sits on an edge; ticks at the decades inside it.
    lo = math.log10(min(r["cost"] for r in rows)) - 0.35
    hi = math.log10(max(r["cost"] for r in rows)) + 0.35
    y_lo, y_hi = 0.6, 1.0

    def x(cost: float) -> float:
        return left + (math.log10(cost) - lo) / (hi - lo) * pw

    def y(rate: float) -> float:
        return top + (y_hi - rate) / (y_hi - y_lo) * ph

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" role="img" '
        'aria-labelledby="t d">',
        '<title id="t">Pass rate against cost per request</title>',
        '<desc id="d">' + "; ".join(
            f"{r['model']}: {r['pass_rate'] * 100:.1f}% pass rate, {money(r['cost'])} per request" for r in rows
        ) + "</desc>",
        f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        f'<text x="{left}" y="24" font-size="15" font-weight="600" fill="{TEXT_PRIMARY}">'
        "Pass rate against cost per request</text>",
        f'<text x="{left}" y="42" font-size="12" fill="{TEXT_SECONDARY}">'
        f"21 cases × 3 repeats per model, {rows[0]['date']}. Bars: min–max pass rate over the repeats.</text>",
    ]
    for tick in (0.6, 0.7, 0.8, 0.9, 1.0):
        ty = y(tick)
        out.append(f'<line x1="{left}" x2="{left + pw}" y1="{ty:.1f}" y2="{ty:.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{ty + 4:.1f}" font-size="11" text-anchor="end" fill="{TEXT_SECONDARY}">{pct(tick)}</text>')
    for e in range(math.ceil(lo), math.floor(hi) + 1):
        tx = x(10 ** e)
        out.append(f'<line x1="{tx:.1f}" x2="{tx:.1f}" y1="{top + ph}" y2="{top + ph + 4}" stroke="{TEXT_SECONDARY}"/>')
        label = f"${10 ** e:.{max(0, -e)}f}"
        out.append(f'<text x="{tx:.1f}" y="{top + ph + 18}" font-size="11" text-anchor="middle" fill="{TEXT_SECONDARY}">{label}</text>')
    out.append(f'<line x1="{left}" x2="{left + pw}" y1="{top + ph}" y2="{top + ph}" stroke="{TEXT_SECONDARY}"/>')
    out.append(
        f'<text x="{left + pw / 2}" y="{height - 14}" font-size="12" text-anchor="middle" fill="{TEXT_SECONDARY}">'
        "Cost per request, USD, log scale (local model: electricity estimate)</text>"
    )
    out.append(
        f'<text transform="translate(16 {top + ph / 2}) rotate(-90)" font-size="12" text-anchor="middle" '
        f'fill="{TEXT_SECONDARY}">Pass rate</text>'
    )
    for r, color in zip(rows, SERIES):
        cx, cy = x(r["cost"]), y(r["pass_rate"])
        out.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(r["max"]):.1f}" y2="{y(r["min"]):.1f}" '
                   f'stroke="{color}" stroke-width="2" stroke-linecap="round"/>')
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="{color}" stroke="{SURFACE}" stroke-width="2"/>')
        anchor, dx = ("end", -12) if cx > left + pw * 0.75 else ("start", 12)
        out.append(f'<text x="{cx + dx:.1f}" y="{cy - 2:.1f}" font-size="12" font-weight="600" '
                   f'text-anchor="{anchor}" fill="{TEXT_PRIMARY}">{short_name(r["model"])}</text>')
        out.append(f'<text x="{cx + dx:.1f}" y="{cy + 13:.1f}" font-size="11" text-anchor="{anchor}" '
                   f'fill="{TEXT_SECONDARY}">{r["pass_rate"] * 100:.1f}% · {money(r["cost"])}'
                   f'{" electricity" if r["local"] else ""}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path, help="results files, one per model")
    parser.add_argument("--svg", type=Path, default=DEFAULT_SVG, help="where to write the chart")
    args = parser.parse_args()
    rows = load(args.files)
    print(table(rows))
    args.svg.parent.mkdir(parents=True, exist_ok=True)
    args.svg.write_text(svg(rows), encoding="utf-8")
    print(f"\nChart: {args.svg}")


if __name__ == "__main__":
    main()
