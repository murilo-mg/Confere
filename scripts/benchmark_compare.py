"""Medição local sintética e reproduzível (um processo por caso, Linux)."""

import argparse
import csv
import json
import resource
import tempfile
from pathlib import Path
from time import perf_counter

import xlsxwriter

from confere.config import Limits
from confere.domain.contracts import Manifest, Profile
from confere.domain.jsonio import validate_json
from confere.engine import MAX_COMPARE_BYTES, Comparison, _build_payload
from confere.ingest.model import IngestError


def benchmark(fmt: str, rows: int, scenario: str, rule_count: int) -> dict:
    if not 1 <= rows <= 50_000 or not 1 <= rule_count <= 50:
        raise ValueError("rows entre 1 e 50000; rules entre 1 e 50")
    layout = {"format": fmt, "last_column": rule_count + 1}
    if fmt == "csv":
        layout["csv"] = {}
    else:
        layout["sheet"] = "Dados"
    header = ["ID"] + [f"Valor{i}" for i in range(rule_count)]
    profile = Profile.model_validate_json(
        json.dumps(
            {
                "profile_id": "benchmark",
                "name": "Sintético",
                "left": layout,
                "right": layout,
                "keys": [
                    {"left": {"index": 1, "header": "ID"}, "right": {"index": 1, "header": "ID"}}
                ],
                "comparisons": [
                    {
                        "rule_id": f"r{i}",
                        "kind": "decimal",
                        "absolute_tolerance": "0",
                        "decimal_locale": "pt-BR",
                        "left": {"index": i + 2, "header": header[i + 1]},
                        "right": {"index": i + 2, "header": header[i + 1]},
                    }
                    for i in range(rule_count)
                ],
            }
        )
    )
    with tempfile.TemporaryDirectory(prefix="confere-compare-") as temp:
        paths = [Path(temp) / f"{side}.{fmt}" for side in ("left", "right")]

        def key(index: int, right: bool) -> str:
            if scenario == "duplicate":
                return "duplicada"
            if scenario == "exclusive":
                return f"{'B' if right else 'A'}{index:06d}"
            return f"{index:06d}"

        for right, path in enumerate(paths):
            if fmt == "csv":
                with path.open("w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f, delimiter=";")
                    writer.writerow(header)
                    for i in range(rows):
                        writer.writerow([key(i, bool(right)), *(["123,45"] * rule_count)])
            else:
                with xlsxwriter.Workbook(path, {"constant_memory": True}) as book:
                    sheet = book.add_worksheet("Dados")
                    sheet.write_row(0, 0, header)
                    for i in range(rows):
                        sheet.write_string(i + 1, 0, key(i, bool(right)))
                        for j in range(rule_count):
                            sheet.write_number(i + 1, j + 1, 123.45)
        start = perf_counter()
        result = {
            "format": fmt,
            "scenario": scenario,
            "rows_per_source": rows,
            "rules": rule_count,
            "input_bytes": sum(path.stat().st_size for path in paths),
        }
        try:
            payload = _build_payload(
                profile, *paths, Limits.from_env(), "benchmark", MAX_COMPARE_BYTES
            )
            built = perf_counter()
            manifest = validate_json(Manifest, payload, max_bytes=MAX_COMPARE_BYTES)
            checked = perf_counter()
            summary = Comparison(manifest, payload).summary(show_totals=True)
            end = perf_counter()
            assert summary["input_rows_left"] == summary["input_rows_right"] == rows
            expected = (
                1 if scenario == "duplicate" else 2 * rows if scenario == "exclusive" else rows
            )
            assert summary["result_groups"] == expected
            result.update(
                status="ok",
                groups=expected,
                manifest_bytes=len(payload),
                build_seconds=round(built - start, 3),
                validate_seconds=round(checked - built, 3),
                summary_seconds=round(end - checked, 3),
                seconds=round(end - start, 3),
            )
        except IngestError as exc:
            result.update(status="refused", code=exc.code, seconds=round(perf_counter() - start, 3))
        result["peak_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=["csv", "xlsx"], required=True)
    parser.add_argument("--rows", type=int, required=True)
    parser.add_argument(
        "--scenario", choices=["paired", "exclusive", "duplicate"], default="paired"
    )
    parser.add_argument("--rules", type=int, default=1)
    args = parser.parse_args()
    print(
        json.dumps(benchmark(args.format, args.rows, args.scenario, args.rules), ensure_ascii=False)
    )
