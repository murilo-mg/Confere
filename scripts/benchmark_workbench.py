"""Ensaio isolado do fluxo real (sintético, Linux, sem navegador/rede)."""

import argparse
import csv
import json
import resource
import tempfile
import time
from pathlib import Path

import xlsxwriter

from confere.export_xlsx import export_xlsx
from confere.review_app import load_review_manifest
from confere.workbench import Session
from confere.workspace import Workspace


def generate(root: Path, fmt: str, rows: int) -> tuple[Path, Path, Path]:
    layout = {"format": fmt, "last_column": 2}
    if fmt == "xlsx":
        layout["sheet"] = "Dados"
    else:
        layout["csv"] = {}
    col = {"index": 1, "header": "ID"}
    value = {"index": 2, "header": "Valor"}
    profile = {
        "profile_id": "bench-local",
        "name": "Conferência sintética",
        "left": layout,
        "right": layout,
        "keys": [{"left": col, "right": col}],
        "comparisons": [
            {
                "rule_id": "valor",
                "kind": "decimal",
                "absolute_tolerance": "0",
                "decimal_locale": "pt-BR",
                "left": value,
                "right": value,
            }
        ],
    }
    config = root / "profile.json"
    config.write_text(json.dumps(profile), encoding="utf-8")
    sources = []
    for side in ("a", "b"):
        path = root / f"{side}.{fmt}"
        sources.append(path)
        if fmt == "csv":
            with path.open("w", newline="", encoding="utf-8") as stream:
                out = csv.writer(stream, delimiter=";")
                out.writerow(["ID", "Valor"])
                for n in range(rows):
                    out.writerow([f"K{n:06d}", 100 + (side == "b" and n % 10 == 0)])
        else:
            with xlsxwriter.Workbook(path, {"constant_memory": True}) as book:
                sheet = book.add_worksheet("Dados")
                sheet.write_row(0, 0, ["ID", "Valor"])
                for n in range(rows):
                    sheet.write_row(n + 1, 0, [f"K{n:06d}", 100 + (side == "b" and n % 10 == 0)])
    return config, *sources


def benchmark(fmt: str, rows: int) -> dict:
    if not 1 <= rows <= 5000:
        raise ValueError("use de 1 a 5000 registros por fonte")
    with tempfile.TemporaryDirectory(prefix="confere-workbench-") as path:
        root = Path(path)
        inputs = generate(root, fmt, rows)
        with Workspace(root / "runs") as workspace:
            run = workspace.create()
            session = Session(run, inputs, "local-benchmark", 8765, False)
            try:
                times = {}
                for stage, expected in (("prepare", "prepared"), ("compare", "ready")):
                    start = time.perf_counter()
                    session.start(stage)
                    session.thread.join()
                    times[stage + "_seconds"] = round(time.perf_counter() - start, 3)
                    if session.state != expected:
                        raise RuntimeError(f"benchmark recusado: {session.error}")
                comparison = load_review_manifest(run / "result.manifest.json")
                summary = comparison.summary()
                divergent = (rows + 9) // 10
                assert summary["groups_by_status"]["divergent"] == divergent
                assert summary["groups_by_status"]["matched"] == rows - divergent
                assert summary["input_rows_left"] == summary["input_rows_right"] == rows
                start = time.perf_counter()
                xlsx = export_xlsx(comparison.manifest, (), session.store.manifest_hash)
                times["export_seconds"] = round(time.perf_counter() - start, 3)
                return {
                    "format": fmt,
                    "records_per_source": rows,
                    "matched": rows - divergent,
                    "divergent": divergent,
                    "manifest_bytes": len(comparison.payload),
                    "xlsx_bytes": len(xlsx),
                    "child_peak_rss_mib": round(
                        resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024, 1
                    ),
                    "parent_peak_rss_mib": round(
                        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1
                    ),
                    **times,
                }
            finally:
                session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=["csv", "xlsx"], required=True)
    parser.add_argument("--rows", type=int, required=True)
    options = parser.parse_args()
    print(json.dumps(benchmark(options.format, options.rows), ensure_ascii=False))
