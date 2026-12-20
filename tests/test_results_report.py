"""The results table and chart are built only from the results files they are given."""

import importlib.util
import json
from pathlib import Path
from xml.etree import ElementTree

_spec = importlib.util.spec_from_file_location(
    "results_report", Path(__file__).parents[1] / "scripts" / "results_report.py"
)
results_report = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(results_report)


def _results_file(tmp_path: Path, model: str, pricing: dict, **summary) -> Path:
    base = {
        "passed": 50, "runs": 63, "pass_rate": 0.794, "pass_rate_min": 0.714, "pass_rate_max": 0.857,
        "approval_skipped": 1, "approval_required_runs": 9, "avg_input_tokens": 3000.0,
        "avg_output_tokens": 300.0, "latency_p50_ms": 4000.0, "latency_p95_ms": 9000.0,
        "avg_api_cost": 0.0, "avg_electricity_cost": None,
    }
    base.update(summary)
    path = tmp_path / f"{model.replace(':', '-').replace('/', '-')}.json"
    path.write_text(json.dumps({"model": model, "date": "2026-12-20", "pricing": pricing, "summary": base}))
    return path


def test_table_and_chart_come_from_the_files(tmp_path):
    local = _results_file(tmp_path, "ollama:tiny", {"local": True}, avg_electricity_cost=0.0002)
    api = _results_file(
        tmp_path, "openrouter:vendor/big", {"input_per_mtok": 1.0},
        pass_rate=0.952, passed=60, avg_api_cost=0.0123, approval_skipped=0,
    )
    rows = results_report.load([local, api])

    table = results_report.table(rows)
    assert "**79.4%** (50/63; 71%–86%)" in table
    assert r"\$0 API, ~\$0.0002 electricity" in table
    assert r"| 0/9 | \$0.012 |" in table
    assert "4.0 s / 9.0 s" in table

    svg = results_report.svg(rows)
    ElementTree.fromstring(svg)  # well-formed
    assert "tiny" in svg and "big" in svg
    assert "95.2%" in svg
