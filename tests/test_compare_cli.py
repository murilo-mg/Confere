import json
import os
import stat
from pathlib import Path

from confere.__main__ import main
from confere.domain.contracts import Manifest
from confere.domain.jsonio import MANIFEST_BYTES, read_contract

DIR = Path(__file__).resolve().parents[1] / "examples/pedidos_notas"
ARGS = [
    "compare",
    str(DIR / "profile.json"),
    "--left",
    str(DIR / "pedidos.csv"),
    "--right",
    str(DIR / "notas.csv"),
]


def test_cli_summary_and_private_manifest(tmp_path, capsys):
    output = tmp_path / "new.manifest.json"
    assert main(ARGS + ["--manifest", str(output)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["groups_by_status"]["divergent"] == 1
    assert "decimal_totals" not in summary
    assert stat.S_IMODE(output.stat().st_mode) == 0o600
    manifest = read_contract(Manifest, output, max_bytes=MANIFEST_BYTES)
    assert manifest.run_id == summary["run_id"]
    assert output.stat().st_size == summary["manifest_bytes"]
    assert main(["validate", "manifest", str(output)]) == 0
    assert "Contrato válido" in capsys.readouterr().out
    assert main(ARGS + ["--show-totals"]) == 0
    assert json.loads(capsys.readouterr().out)["decimal_totals"]["valor"]["difference"] == "25.00"
    original = output.read_bytes()
    assert main(ARGS + ["--manifest", str(output)]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "manifest_exists" in captured.err
    assert output.read_bytes() == original
    assert list(tmp_path.iterdir()) == [output]


def test_symlink_and_io_failures_no_success(tmp_path, capsys, monkeypatch):
    missing = tmp_path / "missing.json"
    link = tmp_path / "link.json"
    link.symlink_to(missing)
    assert main(ARGS + ["--manifest", str(link)]) == 1
    assert link.is_symlink() and not missing.exists()
    assert not capsys.readouterr().out
    assert main(ARGS + ["--manifest", str(tmp_path / "bad.csv")]) == 1
    assert not capsys.readouterr().out

    def fail(_):
        raise OSError("SECRET")

    monkeypatch.setattr(os, "fsync", fail)
    assert main(ARGS + ["--manifest", str(missing)]) == 1
    output = capsys.readouterr()
    assert not output.out and "SECRET" not in output.err
    assert list(tmp_path.iterdir()) == [link]


def test_bad_source_does_not_create_file(tmp_path, capsys):
    broken = tmp_path / "broken.csv"
    broken.write_text("SEGREDO;Valor previsto;Nota\n")
    args = ARGS.copy()
    args[3] = str(broken)
    out = tmp_path / "out.json"
    assert main(args + ["--manifest", str(out)]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "SEGREDO" not in captured.err
    assert not out.exists()


def test_refuse_symlink_destination_directory(tmp_path, capsys):
    folder = tmp_path / "dest"
    folder.mkdir()
    link = tmp_path / "alias"
    link.symlink_to(folder, target_is_directory=True)
    assert main(ARGS + ["--manifest", str(link / "out.json")]) == 1
    assert not capsys.readouterr().out and not list(folder.iterdir())


def test_refuse_shared_output_directory(tmp_path, capsys):
    folder = tmp_path / "shared"
    folder.mkdir()
    folder.chmod(0o777)
    assert main(ARGS + ["--manifest", str(folder / "out.json")]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "manifest_directory" in captured.err
    assert not list(folder.iterdir())


def test_unsupported_publication_platform(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(os, "supports_dir_fd", set())
    assert main(ARGS + ["--manifest", str(tmp_path / "out.json")]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "manifest_platform" in captured.err
    assert not list(tmp_path.iterdir())
