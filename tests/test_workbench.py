import hashlib
import json
import os
import shutil
import time
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from confere import workbench, workspace
from confere.__main__ import main
from confere.workbench import Session, create_workbench_app
from confere.workspace import MARKER, Workspace

EXAMPLE = Path("examples/pedidos_notas").absolute()
TOKEN = "synthetic-workbench-token"
BASE = "http://127.0.0.1:8765"
HEADERS = {"X-Confere-Token": TOKEN}
POST = {**HEADERS, "Origin": BASE}


def inputs(tmp_path):
    result = []
    for name in ("profile.json", "pedidos.csv", "notas.csv"):
        dest = tmp_path / name
        shutil.copyfile(EXAMPLE / name, dest)
        result.append(dest)
    return tuple(result)


def wait_for(session, state):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        status = session.status()
        if status["state"] not in ("preparing", "comparing", "finalizing"):
            assert status["state"] == state, status["error"]
            return status
        time.sleep(0.03)
    pytest.fail("worker não terminou")


@pytest.fixture
def local(tmp_path):
    originals = inputs(tmp_path)
    with Workspace(tmp_path / "runs") as space:
        session = Session(space.create(), originals, TOKEN, 8765, True)
        try:
            with TestClient(create_workbench_app(session), base_url=BASE) as client:
                yield space, session, client, originals
        finally:
            session.close()


def prepare(client, session):
    assert client.post("/api/workbench/prepare", headers=POST).status_code == 200
    return wait_for(session, "prepared")


def test_end_to_end_reopen_and_integrity(local):
    space, session, client, originals = local
    original_bytes = [p.read_bytes() for p in originals]
    assert client.get("/setup").status_code == 200
    assert client.get("/setup.css").status_code == 200
    assert client.get("/setup.js").status_code == 200
    assert client.get("/api/workbench").status_code == 401
    assert client.get("/api/summary", headers=HEADERS).status_code == 404
    assert client.post("/api/workbench/compare", headers=POST).status_code == 409
    assert client.post("/api/workbench/prepare", headers=HEADERS).status_code == 403
    assert (
        client.post("/api/workbench/prepare", headers={**POST, "Host": "evil.test"}).status_code
        == 403
    )
    assert client.post("/api/workbench/prepare", headers=POST, content="x").status_code == 400
    report = prepare(client, session)["report"]
    assert report["left"]["preview"] == []
    assert report["profile_sha256"] == hashlib.sha256(original_bytes[0]).hexdigest()
    assert report["profile"]["keys"][0]["left"]["header"] == "Pedido"
    assert client.post("/api/workbench/prepare", headers=POST).status_code == 409
    assert client.post("/api/workbench/compare", headers=POST).status_code == 200
    wait_for(session, "ready")
    assert client.get("/api/summary").status_code == 401
    data = client.get("/api/summary", headers=HEADERS).json()
    assert data["result_groups"] == 7
    path = "/api/results/r000002/review"
    body = {"decision": "investigate", "note": "Revisar no piloto", "expected_review_id": None}
    assert client.post(path, json=body, headers=POST).status_code == 200
    export = client.get("/api/export", headers=HEADERS)
    assert export.status_code == 200
    book = load_workbook(BytesIO(export.content), read_only=True)
    assert "Revisões" in book.sheetnames
    book.close()
    assert [p.read_bytes() for p in originals] == original_bytes
    assert space.list()[0]["retained"]
    for file in session.run.iterdir():
        assert file.stat().st_mode & 0o077 == 0
    resumed = Session(session.run, (), TOKEN, 8765, True)
    try:
        resumed.open_review(reopening=True)
        assert resumed.status()["state"] == "ready"
        assert len(resumed.store.events()) == 1
        assert resumed.store.manifest_hash == session.store.manifest_hash
    finally:
        resumed.close()


@pytest.mark.parametrize("index", [0, 1, 2])
def test_change_after_confirmation_rejected(local, index):
    _, session, client, originals = local
    prepare(client, session)
    with originals[index].open("ab") as stream:
        stream.write(b"\n")
    assert client.post("/api/workbench/compare", headers=POST).status_code == 200
    assert wait_for(session, "failed")["error"] == "source_changed"
    assert client.get("/api/summary", headers=HEADERS).status_code == 404
    assert not (session.run / "result.manifest.json").exists()


def test_header_and_invalid_origin(local):
    _, session, client, originals = local
    originals[1].write_text("Wrong;Valor previsto;Nota\nA;1;A\n")
    assert (
        client.post(
            "/api/workbench/prepare", headers={**POST, "Origin": "http://evil.test"}
        ).status_code
        == 403
    )
    assert client.post("/api/workbench/prepare", headers=POST).status_code == 200
    assert wait_for(session, "failed")["error"] == "header_changed"
    assert client.post("/api/workbench/unknown", headers=POST).status_code == 404
    assert client.post("/api/workbench/cancel", headers=POST).status_code == 409


def test_timeout_and_cancel(local, monkeypatch):
    _, session, client, _ = local
    monkeypatch.setattr(workbench, "WALL_SECONDS", 0.001)
    assert client.post("/api/workbench/prepare", headers=POST).status_code == 200
    assert wait_for(session, "failed")["error"] == "timeout"
    assert session.process is None


def test_cancel(local, monkeypatch):
    import sys

    _, session, client, _ = local
    popen = workbench.subprocess.Popen

    def slow_worker(_args, **kwargs):
        return popen([sys.executable, "-c", "import time; time.sleep(10)"], **kwargs)

    monkeypatch.setattr(workbench.subprocess, "Popen", slow_worker)
    assert client.post("/api/workbench/prepare", headers=POST).status_code == 200
    for _ in range(100):
        if session.process is not None:
            break
        time.sleep(0.01)
    else:
        pytest.fail("processo não iniciado")
    assert client.post("/api/workbench/cancel", headers=POST).status_code == 200
    assert wait_for(session, "cancelled")["error"] is None
    assert client.get("/api/summary", headers=HEADERS).status_code == 404


def test_workspace_privacy_quota_lock_and_expiry(tmp_path, monkeypatch):
    root = tmp_path / "runs"
    monkeypatch.setattr(workspace, "MAX_RUNS", 2)
    with Workspace(root) as space:
        with pytest.raises(BlockingIOError), Workspace(root):
            pytest.fail("outra sessão adquiriu o bloqueio")
        a, b = space.create(), space.create()
        with pytest.raises(ValueError, match="limite"):
            space.create()
        with pytest.raises(ValueError):
            space.remove("../outside")
        os.utime(a / MARKER, (1, 1))
        assert space.purge_expired() == 1
        assert not a.exists() and b.exists()
        space.remove(b.name[4:])
        assert space.list() == []
    root.chmod(0o755)
    with pytest.raises(ValueError), Workspace(root):
        pass
    root.chmod(0o700)
    symlink = tmp_path / "symlink"
    symlink.symlink_to(root, target_is_directory=True)
    with pytest.raises(ValueError), Workspace(symlink):
        pass


def test_unknown_directory_never_deleted(tmp_path):
    root = tmp_path / "runs"
    root.mkdir(mode=0o700)
    unrelated = root / "unrelated.txt"
    unrelated.write_text("keep")
    with pytest.raises(ValueError), Workspace(root):
        pass
    assert unrelated.read_text() == "keep"


def test_cli_runs_and_invalid_inputs(tmp_path, capsys):
    root = tmp_path / "runs"
    with Workspace(root) as space:
        run = space.create().name[4:]
    assert main(["runs", "--workspace", str(root)]) == 0
    assert json.loads(capsys.readouterr().out)["runs"][0]["run_id"] == run
    assert main(["runs", "--workspace", str(root), "--delete", run]) == 0
    assert json.loads(capsys.readouterr().out)["runs"] == []
    assert main(["workbench", "--profile", "some.json"]) == 1
    assert main(["workbench", "--resume", run, "--left", "some.csv"]) == 1


def test_xlsx_workbench_and_gabarito():
    from scripts.benchmark_workbench import benchmark

    result = benchmark("xlsx", 20)
    assert result["matched"] == 18 and result["divergent"] == 2
    assert result["manifest_bytes"] > 0 and result["xlsx_bytes"] > 0


def test_worker_preflight_report_and_corruption(tmp_path):
    from confere.workbench_worker import execute, read_report

    originals = inputs(tmp_path)
    with Workspace(tmp_path / "runs") as space:
        run = space.create()
        execute("prepare", run, *originals)
        assert read_report(run)["left"]["input_rows"] == 6
        execute("compare", run, *originals)
        report = run / "preflight.json"
        data = json.loads(report.read_bytes())
        data["right"]["rows_pending"] += 1
        report.write_text(json.dumps(data))
        with pytest.raises(ValueError, match="prévia"):
            read_report(run)
        report.write_text('{"profile_id": "bad"}')
        with pytest.raises(ValueError):
            read_report(run)


def test_cli_session_cleanup_and_resume(tmp_path, monkeypatch, capsys):
    import uvicorn

    profile, left, right = inputs(tmp_path)
    root = tmp_path / "runs"
    calls = []

    def fake_server(app, **kwargs):
        assert kwargs["host"] == "127.0.0.1"
        assert not kwargs["proxy_headers"] and not kwargs["access_log"]
        # O token vem do terminal, não da API.
        token = capsys.readouterr().out.split("#token=")[-1].splitlines()[0]
        headers = {"X-Confere-Token": token, "Origin": BASE}
        with TestClient(app, base_url=BASE) as client:
            state = client.get("/api/workbench", headers=headers).json()["state"]
            if state == "idle":
                for stage, expected in (("prepare", "prepared"), ("compare", "ready")):
                    assert (
                        client.post("/api/workbench/" + stage, headers=headers).status_code == 200
                    )
                    for _ in range(300):
                        status = client.get("/api/workbench", headers=headers).json()
                        if status["state"] == expected:
                            break
                        assert status["state"] != "failed"
                        time.sleep(0.02)
                    else:
                        pytest.fail("etapa não terminou")
            assert client.get("/api/summary", headers=headers).status_code == 200
            calls.append(state)

    monkeypatch.setattr(uvicorn, "run", fake_server)
    args = [
        "workbench",
        "--workspace",
        str(root),
        "--profile",
        str(profile),
        "--left",
        str(left),
        "--right",
        str(right),
    ]
    assert main(args) == 0
    with Workspace(root) as space:
        assert space.list() == []
    assert main(args + ["--keep"]) == 0
    with Workspace(root) as space:
        saved = space.list()
        assert len(saved) == 1 and saved[0]["retained"]
    assert main(["workbench", "--workspace", str(root), "--resume", saved[0]["run_id"]]) == 0
    assert calls == ["idle", "idle", "ready"]
    assert main(args + ["--port", "80"]) == 1


def test_worker_rejects_truncated_xlsx(tmp_path):
    from scripts.benchmark_workbench import generate

    originals = generate(tmp_path, "xlsx", 5)
    originals[1].write_bytes(b"PK\x03\x04corrompido")
    with Workspace(tmp_path / "runs") as space:
        session = Session(space.create(), originals, TOKEN, 8765, False)
        try:
            session.start("prepare")
            assert wait_for(session, "failed")["error"] != "source_changed"
            assert not (session.run / "result.manifest.json").exists()
        finally:
            session.close()


def test_existing_run_does_not_accept_modified_manifest(local):
    _, session, client, _ = local
    prepare(client, session)
    assert client.post("/api/workbench/compare", headers=POST).status_code == 200
    wait_for(session, "ready")
    manifest = session.run / "result.manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    other = Session(session.run, (), TOKEN, 8765, True)
    try:
        with pytest.raises(ValueError):
            other.open_review(reopening=True)
        assert other.review_app is None
    finally:
        other.close()


def test_retained_history_missing_fails_closed(local):
    _, session, client, _ = local
    prepare(client, session)
    assert client.post("/api/workbench/compare", headers=POST).status_code == 200
    wait_for(session, "ready")
    (session.run / "review.sqlite").unlink()
    resumed = Session(session.run, (), TOKEN, 8765, True)
    try:
        with pytest.raises(ValueError, match="histórico"):
            resumed.open_review(reopening=True)
        assert resumed.review_app is None
    finally:
        resumed.close()
