"""Ensaio sintético local: tempo e RSS do processo (Linux, inclui geração)."""

import argparse
import csv
import json
import resource
import tempfile
from pathlib import Path
from time import perf_counter

import xlsxwriter

from confere.domain.contracts import Profile
from confere.ingest.pipeline import prepare_pair

ROOT = Path(__file__).resolve().parents[1]


def benchmark(fmt: str, rows: int) -> dict:
    if not 1 <= rows <= 50_000:
        raise ValueError("rows entre 1 e 50000")
    profile_data = json.loads((ROOT / "examples/pedidos_notas/profile.json").read_bytes())
    with tempfile.TemporaryDirectory(prefix="confere-benchmark-") as temp:
        paths = []
        for side, header in (
            ("left", ["Pedido", "Valor previsto", "Nota"]),
            ("right", ["Referencia", "Valor cobrado", "Nota"]),
        ):
            path = Path(temp) / f"{side}.{fmt}"
            paths.append(path)
            if fmt == "csv":
                with path.open("w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f, delimiter=";")
                    writer.writerow(header)
                    for i in range(rows):
                        writer.writerow((f"{i:06d}", "123,45", "sintetico"))
            else:
                layout = profile_data[side]
                layout.pop("csv")
                layout.update(format="xlsx", sheet="Dados")
                with xlsxwriter.Workbook(path, {"constant_memory": True}) as book:
                    sheet = book.add_worksheet("Dados")
                    sheet.write_row(0, 0, header)
                    for i in range(rows):
                        sheet.write_string(i + 1, 0, f"{i:06d}")
                        sheet.write_number(i + 1, 1, 123.45)
                        sheet.write_string(i + 1, 2, "sintetico")
        profile = Profile.model_validate_json(json.dumps(profile_data))
        start = perf_counter()
        result = prepare_pair(profile, *paths, preview=0)
        elapsed = perf_counter() - start
        assert result["left"]["rows_ready"] == result["right"]["rows_ready"] == rows
        return {
            "format": fmt,
            "rows_per_source": rows,
            "selected_cells": rows * 6,
            "input_bytes": sum(path.stat().st_size for path in paths),
            "seconds": round(elapsed, 3),
            "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=["csv", "xlsx"], required=True)
    parser.add_argument("--rows", type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.format, args.rows), ensure_ascii=False))
