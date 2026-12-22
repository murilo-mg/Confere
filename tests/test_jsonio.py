from pathlib import Path

import pytest

from confere.__main__ import main
from confere.domain.contracts import Profile
from confere.domain.jsonio import PROFILE_BYTES, validate_json

PROFILE = Path(__file__).resolve().parents[1] / "examples/pedidos_notas/profile.json"


def test_profile_boundary_accepts_original() -> None:
    assert validate_json(Profile, PROFILE.read_bytes(), max_bytes=PROFILE_BYTES).version == 1


@pytest.mark.parametrize(
    "raw",
    [b'{"x":1,"x":2}', b'{"x":{"a":1,"a":2}}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":"\xff"}'],
)
def test_json_rejects_ambiguous_or_invalid_input(raw: bytes) -> None:
    with pytest.raises(ValueError):
        validate_json(Profile, raw, max_bytes=PROFILE_BYTES)


def test_read_limit_and_redacted_cli(tmp_path, capsys) -> None:
    path = tmp_path / "profile.json"
    path.write_bytes(b'{"x":"SECRET-VALUE","x":2}')
    assert main(["validate", "profile", str(path)]) == 1
    assert "SECRET-VALUE" not in capsys.readouterr().err
    path.write_bytes(b" " * (PROFILE_BYTES + 1))
    assert main(["validate", "profile", str(path)]) == 1


def test_cli_validate_and_schema(capsys) -> None:
    import json

    assert main(["validate", "profile", str(PROFILE)]) == 0
    assert "Contrato válido" in capsys.readouterr().out
    assert main(["schema", "manifest"]) == 0
    assert json.loads(capsys.readouterr().out)["title"] == "Manifest"


def test_nonregular_contract_refused(tmp_path):
    import os

    from confere.domain.jsonio import read_contract
    from confere.localio import LocalReadError

    path = tmp_path / "fifo.json"
    os.mkfifo(path)
    with pytest.raises(LocalReadError, match="arquivo regular"):
        read_contract(Profile, path, max_bytes=PROFILE_BYTES)
    link = tmp_path / "link.json"
    link.symlink_to(PROFILE)
    with pytest.raises(LocalReadError):
        read_contract(Profile, link, max_bytes=PROFILE_BYTES)
