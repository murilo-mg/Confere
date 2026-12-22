import json
from pathlib import Path

from confere.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "examples/pedidos_notas"


def test_inspect_cli(capsys) -> None:
    args = ["inspect", str(DIR / "pedidos.csv"), "--delimiter", "semicolon", "--encoding", "utf-8"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["sheets"][0]["last_row"] == 7
    assert "text" not in result["preview"][0]["cells"][0]
    assert main(args + ["--show-values"]) == 0
    assert json.loads(capsys.readouterr().out)["preview"][0]["cells"][0]["text"] == "Pedido"
    assert main(args + ["--preview", "21"]) == 1
    assert "preview_limit" in capsys.readouterr().err
    assert main(args[:2] + ["--encoding", "utf-8"]) == 1
    assert "csv_dialect" in capsys.readouterr().err


def test_prepare_cli_and_redacted_error(tmp_path, capsys) -> None:
    args = [
        "prepare",
        str(DIR / "profile.json"),
        "--left",
        str(DIR / "pedidos.csv"),
        "--right",
        str(DIR / "notas.csv"),
        "--preview",
        "0",
    ]
    assert main(args) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["left"]["input_rows"] == 6 and data["right"]["input_rows"] == 7
    assert data["left"]["preview"] == []
    broken = tmp_path / "broken.csv"
    broken.write_text("SEGREDO;Valor previsto;Nota\n001;1;\n")
    args[3] = str(broken)
    assert main(args) == 1
    captured = capsys.readouterr()
    assert not captured.out and "header_changed" in captured.err and "SEGREDO" not in captured.err
