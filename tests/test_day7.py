"""Aceite da seleção local e da conferência até o XLSX, somente dados fictícios."""

import json
import sys
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from confere import launcher
from confere.__main__ import main
from confere.workbench import Session, create_workbench_app
from confere.workspace import RETENTION_SECONDS, Workspace
from scripts.benchmark_workbench import generate
from scripts.generate_xlsx_examples import generate as generate_xlsx

BASE = "http://127.0.0.1:8765"
POST = {"Origin": BASE, "X-Confere-Token": "local-test"}


@pytest.mark.parametrize("case", launcher.CASES)
def test_demo_no_display(case, tmp_path, monkeypatch):
    serve = Mock()
    monkeypatch.setattr(launcher, "serve_workbench", serve)
    monkeypatch.setitem(sys.modules, "tkinter", None)
    assert main(["iniciar", "--demo", case, "--workspace", str(tmp_path)]) == 0
    serve.assert_called_once_with(tmp_path, launcher.example(case), None, False, 8765)


@pytest.mark.parametrize("missing", [True, False])
def test_without_tk_or_display(missing, tmp_path, monkeypatch, capsys):
    module = SimpleNamespace(TclError=RuntimeError, Tk=Mock(side_effect=RuntimeError))
    monkeypatch.setitem(sys.modules, "tkinter", None if missing else module)
    assert main(["iniciar", "--workspace", str(tmp_path / "runs")]) == 1
    assert "workbench --help" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "choice",
    [
        None,
        launcher.Selection(resume="a" * 32),
        launcher.Selection(launcher.example("estoque"), True),
    ],
)
def test_dialog_exit(choice, tmp_path, monkeypatch):
    root = Mock()
    monkeypatch.setitem(sys.modules, "tkinter", SimpleNamespace(Tk=lambda: root))
    monkeypatch.setattr(launcher, "_dialog", lambda *_: choice)
    serve = Mock()
    monkeypatch.setattr(launcher, "serve_workbench", serve)
    assert launcher.launch(tmp_path, 8765, None) == 0
    root.destroy.assert_called_once()
    if choice is None:
        serve.assert_not_called()
    else:
        serve.assert_called_once_with(tmp_path, choice.inputs, choice.resume, choice.keep, 8765)


@pytest.mark.parametrize("names", [[""], ["pasta a/arquivo.csv", ""], ["a.csv", None]])
def test_cancel_selection(names):
    ask = Mock(side_effect=names)
    assert launcher.choose_pair(launcher.example("estoque")[0], ask) is None
    assert ask.call_count == len(names)


def test_custom_profile_and_spaces(tmp_path):
    profile = tmp_path / "meu perfil.json"
    origin, _, _ = launcher.example("estoque")
    profile.write_bytes(origin.read_bytes())
    a, b = tmp_path / "fonte A.csv", tmp_path / "fonte B.csv"
    assert launcher.choose_pair(profile, Mock(side_effect=[str(a), str(b)])) == (profile, a, b)
    with pytest.raises(ValueError):
        launcher.choose_pair(profile, Mock(return_value="A.xlsx"))
    profile.write_text('{"version":1,"version":1}')
    ask = Mock()
    with pytest.raises(ValueError):
        launcher.choose_pair(profile, ask)
    ask.assert_not_called()


def wait(session, state):
    session.thread.join(timeout=15)
    assert session.state == state, session.error


@pytest.mark.parametrize("same_path", [False, True])
def test_identical_requires_consent(tmp_path, same_path):
    profile, left, right = generate(tmp_path, "csv", 4)
    if same_path:
        right = left
    else:
        right.write_bytes(left.read_bytes())
    with Workspace(tmp_path / "runs") as store:
        session = Session(store.create(), (profile, left, right), "local-test", 8765, False)
        try:
            session.start("prepare")
            wait(session, "prepared")
            with TestClient(create_workbench_app(session), base_url=BASE) as client:
                url = "/api/workbench/compare"
                assert client.post(url, headers=POST).status_code == 409
                assert session.state == "prepared"
                assert not (session.run / "result.manifest.json").exists()
                headers = {**POST, "X-Confere-Confirm-Identical": "yes"}
                assert client.post(url, headers=headers).status_code == 200
                wait(session, "ready")
        finally:
            session.close()


@pytest.mark.parametrize(
    ("side", "code", "location"),
    [
        ("left", "header_changed", {"row": 1, "column": 2}),
        ("right", "csv_width", {"row": 2}),
        ("right", "sheet", {}),
        ("left", "header_invalid", {"row": 1, "column": 1}),
    ],
)
def test_private_diagnostic(tmp_path, side, code, location):
    profile, a, b = generate(tmp_path, "xlsx" if code == "sheet" else "csv", 4)
    if code == "sheet":
        data = json.loads(profile.read_bytes())
        data[side]["sheet"] = "SECRETO"
        profile.write_text(json.dumps(data))
    elif code == "csv_width":
        b.write_text("ID;Valor\nSECRETO\n")
    elif code == "header_invalid":
        a.write_text(";Valor\nSECRETO;10\n")
    else:
        a.write_text("ID;SECRETO\nA;10\n")
    with Workspace(tmp_path / "runs") as store:
        session = Session(store.create(), (profile, a, b), "local-test", 8765, True)
        try:
            session.start("prepare")
            wait(session, "failed")
            assert session.error == code
            assert session.status()["position"] == {"side": side, **location}
            assert "SECRETO" not in json.dumps(session.status())
            assert not store.list()[0]["retained"]
        finally:
            session.close()


@pytest.mark.parametrize("case", launcher.CASES)
@pytest.mark.parametrize("fmt", ["csv", "xlsx"])
def test_report_after_resume_matches_oracle(tmp_path, case, fmt):
    profile, a, b = launcher.example(case)
    oracle = json.loads((profile.parent / "expected.json").read_bytes())
    if fmt == "xlsx":
        generate_xlsx(tmp_path)
        profile = tmp_path / f"{case}_profile.json"
        a, b = (tmp_path / f"{case}_{p.stem}.xlsx" for p in (a, b))
    inputs = (profile, a, b)
    before = [p.read_bytes() for p in inputs]
    with Workspace(tmp_path / "runs") as store:
        run = store.create()
        session = Session(run, inputs, "local-test", 8765, True)
        try:
            session.start("prepare")
            wait(session, "prepared")
            session.start("compare")
            wait(session, "ready")
            with TestClient(create_workbench_app(session), base_url=BASE) as client:
                decision = {"decision": "investigate", "note": "=1+1", "expected_review_id": None}
                url = "/api/results/r000002/review"
                assert client.post(url, headers=POST, json=decision).status_code == 200
                assert client.post(url, headers=POST, json=decision).status_code == 409
        finally:
            session.close()
        item = store.list()[0]
        assert item["retained"] and item["cleanup_unix"] - item["created_unix"] == RETENTION_SECONDS
        assert item["created_local"] and item["cleanup_local"]
        session = Session(run, (), "new-test", 8765, True)
        try:
            session.open_review(reopening=True)
            with TestClient(create_workbench_app(session), base_url=BASE) as client:
                assert client.get("/api/export", headers=POST).status_code == 401
                response = client.get("/api/export", headers={"X-Confere-Token": "new-test"})
                assert response.status_code == 200
                book = load_workbook(BytesIO(response.content), read_only=True, data_only=False)
                try:
                    assert len(book.sheetnames) == 7
                    groups = list(book["Grupos"].values)[1:]
                    for row, gold in zip(groups, oracle["groups"], strict=True):
                        assert row[1] == gold["status"]
                        assert list(row[2 : 2 + len(gold["key"])]) == gold["key"]
                    checks = {(r[0], r[1]): r for r in list(book["Verificações"].values)[1:]}
                    for row, gold in zip(groups, oracle["groups"], strict=True):
                        if "difference" in gold:
                            rule = "valor" if case == "pedidos_notas" else "quantidade"
                            assert checks[row[0], rule][6] == gold["difference"]
                        if "difference_days" in gold:
                            assert checks[row[0], "data"][7] == gold["difference_days"]
                    reviews = list(book["Revisões"].rows)
                    assert len(reviews) == 2 and reviews[1][-1].data_type == "s"
                    assert reviews[1][-1].value == "=1+1"
                    assert reviews[1][1].value == "r000002"
                finally:
                    book.close()
        finally:
            session.close()
        assert [p.read_bytes() for p in inputs] == before
