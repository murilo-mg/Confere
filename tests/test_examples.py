"""Verifica os gabaritos manualmente especificados, sem depender do futuro motor."""

import csv
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import load_workbook

from confere.domain.contracts import Profile
from scripts.generate_xlsx_examples import generate

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "pedidos_notas": ("pedidos.csv", "notas.csv"),
    "estoque": ("contagem.csv", "sistema.csv"),
}


@pytest.mark.parametrize("name", list(CASES))
def test_goldens_cover_every_input_row_and_arithmetic(name: str) -> None:
    directory = ROOT / "examples" / name
    profile = Profile.model_validate_json((directory / "profile.json").read_bytes())
    expected = json.loads((directory / "expected.json").read_text(encoding="utf-8"))
    tables = []
    for filename in CASES[name]:
        with (directory / filename).open(encoding="utf-8", newline="") as f:
            tables.append(list(csv.reader(f, delimiter=";")))
    for side_index, side in enumerate(("left", "right")):
        table = tables[side_index]
        assert expected[f"input_rows_{side}"] == len(table) - 1
        rows = [row for group in expected["groups"] for row in group[f"{side}_rows"]]
        assert Counter(rows) == Counter(range(2, len(table) + 1))
        for group in expected["groups"]:
            for row in group[f"{side}_rows"]:
                key = [table[row - 1][getattr(k, side).index - 1] for k in profile.keys]
                assert key == group["key"]
    total_left = Decimal(0)
    total_right = Decimal(0)
    pairs = 0
    for group in expected["groups"]:
        if "difference" not in group:
            continue  # inválidos, duplicados e ausentes ficam fora dos totais pareados
        a, b = group["left_rows"][0], group["right_rows"][0]
        rule = profile.comparisons[0]
        left = Decimal(tables[0][a - 1][rule.left.index - 1].replace(",", "."))
        right = Decimal(tables[1][b - 1][rule.right.index - 1].replace(",", "."))
        assert right - left == Decimal(group["difference"])
        divergent = abs(right - left) > rule.absolute_tolerance
        if "difference_days" in group:
            date_rule = profile.comparisons[1]
            d1 = datetime.strptime(tables[0][a - 1][date_rule.left.index - 1], "%d/%m/%Y")
            d2 = datetime.strptime(tables[1][b - 1][date_rule.right.index - 1], "%d/%m/%Y")
            assert (d2 - d1).days == group["difference_days"]
            divergent = divergent or abs((d2 - d1).days) > date_rule.tolerance_days
        assert group["status"] == ("divergent" if divergent else "matched")
        total_left += left
        total_right += right
        pairs += 1
    totals = expected["valid_pair_totals"]
    assert (total_left, total_right, total_right - total_left, pairs) == (
        Decimal(totals["left"]),
        Decimal(totals["right"]),
        Decimal(totals["difference"]),
        totals["pairs"],
    )


def test_xlsx_fixture_preserves_text_and_offset_header(tmp_path: Path) -> None:
    generate(tmp_path)
    assert len(list(tmp_path.glob("*.xlsx"))) == 4
    book = load_workbook(tmp_path / "pedidos_notas_pedidos.xlsx", read_only=True, data_only=False)
    try:
        sheet = book["Dados"]
        assert sheet["A3"].value == "Pedido"
        assert sheet["A4"].value == "001"
        assert sheet["A4"].data_type == "s"
    finally:
        book.close()
