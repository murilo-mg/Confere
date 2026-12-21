"""Cria XLSX sintéticos locais a partir dos CSV versionados (sem alterar originais)."""

import argparse
import csv
from pathlib import Path

import xlsxwriter

ROOT = Path(__file__).resolve().parents[1]


def generate(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for source in sorted((ROOT / "examples").glob("*/*.csv")):
        target = destination / f"{source.parent.name}_{source.stem}.xlsx"
        with source.open(encoding="utf-8", newline="") as file:
            rows = list(csv.reader(file, delimiter=";"))
        with xlsxwriter.Workbook(
            target, {"strings_to_formulas": False, "strings_to_urls": False}
        ) as book:
            sheet = book.add_worksheet("Dados")
            sheet.write_string(0, 0, "EXEMPLO SINTÉTICO")
            # Cabeçalho deslocado e identificadores textuais para o corpus do Dia 2.
            for row_index, row in enumerate(rows, start=2):
                for column_index, value in enumerate(row):
                    if value:
                        sheet.write_string(row_index, column_index, value)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "examples")
    args = parser.parse_args()
    generate(args.out)
