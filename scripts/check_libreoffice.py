"""Ensaio opcional de interoperabilidade, sem arquivos reais ou rede.

Requer soffice instalado. Não faz parte das dependências de produção.
"""

import json
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from openpyxl import Workbook

from confere.domain.contracts import Profile
from confere.ingest.pipeline import inspect_path, prepare_pair


def main() -> None:
    executable = shutil.which("soffice")
    if executable is None:
        raise SystemExit("soffice não encontrado; instale LibreOffice para o ensaio opcional")
    version = subprocess.check_output([executable, "--version"], text=True, timeout=20).strip()
    with tempfile.TemporaryDirectory(prefix="confere-calc-") as temp:
        directory = Path(temp)
        src = directory / "input.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Dados"
        sheet.append(["Pedido", "Valor", "Data"])
        sheet.append(["000123", 123.45, date(2026, 12, 22)])
        sheet["B2"].number_format = "#,##0.00"
        workbook.save(src)
        region = {"format": "xlsx", "sheet": "Dados", "last_column": 3}

        def column(index, header):
            return {"index": index, "header": header}

        profile = Profile.model_validate_json(
            json.dumps(
                {
                    "profile_id": "calc-smoke",
                    "name": "Interoperabilidade sintética",
                    "left": region,
                    "right": region,
                    "keys": [{"left": column(1, "Pedido"), "right": column(1, "Pedido")}],
                    "comparisons": [
                        {
                            "rule_id": "valor",
                            "kind": "decimal",
                            "left": column(2, "Valor"),
                            "right": column(2, "Valor"),
                            "decimal_locale": "pt-BR",
                            "absolute_tolerance": "0",
                        },
                        {
                            "rule_id": "data",
                            "kind": "date",
                            "left": column(3, "Data"),
                            "right": column(3, "Data"),
                            "date_format": "%Y-%m-%d",
                            "tolerance_days": 0,
                        },
                    ],
                }
            )
        )
        expected = ["000123", "123.45", "2026-12-22"]
        # O filtro escolhido pela extensão varia. Exercitar a escolha automática
        # e as duas variantes sem misturar arquivos de conversões anteriores.
        filters = ("xlsx", "xlsx:Calc MS Excel 2007 XML", "xlsx:Calc Office Open XML")
        for index, conversion in enumerate(filters):
            out = directory / f"out-{index}"
            out.mkdir()
            subprocess.run(
                [
                    executable,
                    "--headless",
                    f"-env:UserInstallation={(directory / 'profile').as_uri()}",
                    "--convert-to",
                    conversion,
                    "--outdir",
                    str(out),
                    str(src),
                ],
                check=True,
                capture_output=True,
                timeout=45,
            )
            target = out / src.name
            if not target.is_file():
                raise RuntimeError(f"O LibreOffice não gerou XLSX com {conversion}")
            result = prepare_pair(profile, src, target, show_values=True)
            for side in ("left", "right"):
                assert result[side]["rows_ready"] == 1
                assert [v["normalized"] for v in result[side]["preview"][0]["values"]] == expected
            assert inspect_path(target)["sheets"][0]["last_row"] == 2
        print(
            json.dumps(
                {
                    "libreoffice": version,
                    "canonical_values": expected,
                    "filters": filters,
                    "result": "ok",
                }
            )
        )


if __name__ == "__main__":
    main()
