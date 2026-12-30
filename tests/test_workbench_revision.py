"""Regressões de retenção, confirmação e falhas de armazenamento da bancada."""

import json
import shutil
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from confere.__main__ import main
from confere.domain.contracts import ReviewDecision
from confere.review_store import ReviewStore
from confere.workbench import Session, create_workbench_app
from confere.workspace import Workspace

BASE = "http://127.0.0.1:8765"
TOKEN = "revision-synthetic"
HEADERS = {"X-Confere-Token": TOKEN}


@pytest.fixture
def space(tmp_path):
    with Workspace(tmp_path / "runs") as ws:
        yield ws


def new_session(space, *, keep=True):
    source = Path("examples/pedidos_notas")
    paths = tuple(source / name for name in ("profile.json", "pedidos.csv", "notas.csv"))
    return Session(space.create(), paths, TOKEN, 8765, keep)


def finish(session, action, expected):
    session.start(action)
    session.thread.join(timeout=15)
    assert session.state == expected, session.error


def completed(space, *, keep=True):
    session = new_session(space, keep=keep)
    finish(session, "prepare", "prepared")
    finish(session, "compare", "ready")
    return session


@pytest.mark.parametrize("keep", [False, True])
def test_correct_history_label(space, keep):
    session = completed(space, keep=keep)
    try:
        with TestClient(create_workbench_app(session), base_url=BASE) as client:
            assert client.get("/api/summary", headers=HEADERS).json()["persistent"] is keep
    finally:
        session.close()


def test_preview_replaced_after_display(space):
    session = new_session(space)
    try:
        finish(session, "prepare", "prepared")
        preview = session.run / "preflight.json"
        content = json.loads(preview.read_bytes())
        content["left"]["rows_ready"] -= 1
        content["left"]["rows_pending"] += 1
        preview.write_text(json.dumps(content))
        finish(session, "compare", "failed")
        assert session.review_app is None and not (session.run / "retained").exists()
    finally:
        session.close()


@pytest.mark.parametrize("with_event", [False, True])
def test_reject_unrelated_history_even_if_empty(space, with_event):
    first = completed(space)
    if with_event:
        first.store.add("r000002", ReviewDecision.INVESTIGATE, "Conferir", None)
    first.close()
    second = completed(space)
    second.close()
    shutil.copyfile(first.run / "review.sqlite", second.run / "review.sqlite")
    resumed = Session(second.run, (), TOKEN, 8765, True)
    try:
        with pytest.raises(ValueError):
            resumed.open_review(reopening=True)
        assert resumed.review_app is None
    finally:
        resumed.close()


def test_corrupt_retention_does_not_block_other_runs(space):
    damaged = space.create()
    marker = damaged / "retained"
    marker.write_bytes(b"incomplete")
    marker.chmod(0o600)
    other = space.create()
    assert other.exists()
    assert not next(item for item in space.list() if item["run_id"] == damaged.name[4:])["retained"]
    space.remove(damaged.name[4:])
    assert other.exists()


def test_full_db_preserves_sqlite_error_and_existing_events(tmp_path):
    db = ReviewStore("myrun", "a" * 64, {"r1"}, tmp_path / "test.sqlite")
    try:
        pages = db.db.execute("PRAGMA page_count").fetchone()[0]
        db.db.execute(f"PRAGMA max_page_count={pages}")
        last = None
        with pytest.raises(sqlite3.Error) as exc:
            for _ in range(15):
                event = db.add("r1", ReviewDecision.INVESTIGATE, "x" * 1800, last)
                last = event.review_id
        assert exc.value.sqlite_errorcode == sqlite3.SQLITE_FULL
        assert not db.db.in_transaction
        assert db.events()[-1].review_id == last
    finally:
        db.close()


def test_empty_id_does_not_create_run(tmp_path, monkeypatch):
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda *a, **kw: pytest.fail("não iniciar sem ID"))
    root = tmp_path / "empty"
    assert main(["workbench", "--workspace", str(root), "--resume", ""]) == 1
    assert not root.exists()


def test_retained_preview_changed_after_close(space):
    session = completed(space)
    session.close()
    path = session.run / "preflight.json"
    data = json.loads(path.read_bytes())
    data["profile_sha256"] = "0" * 64
    path.write_text(json.dumps(data))
    other = Session(session.run, (), TOKEN, 8765, True)
    with pytest.raises(ValueError, match="histórico incompatível"):
        other.open_review(reopening=True)
    assert other.review_app is None


def test_full_db_api_and_reopen_preserve_review(space):
    session = completed(space)
    try:
        conn = session.store.db
        pages = conn.execute("PRAGMA page_count").fetchone()[0]
        conn.execute(f"PRAGMA max_page_count={pages}")
        last = None
        path = "/api/results/r000002/review"
        with TestClient(create_workbench_app(session), base_url=BASE) as client:
            for _ in range(12):
                body = {
                    "decision": "investigate",
                    "note": "n" * 1900,
                    "expected_review_id": last,
                }
                result = client.post(path, json=body, headers={**HEADERS, "Origin": BASE})
                if result.status_code == 507:
                    assert "não salva" in result.json()["detail"]
                    break
                assert result.status_code == 200
                last = result.json()["review_id"]
            else:
                pytest.fail("esperava esgotamento do banco")
        assert last is not None
    finally:
        session.close()
    resumed = Session(session.run, (), "new-token", 8765, True)
    try:
        resumed.open_review(reopening=True)
        assert resumed.store.events()[-1].review_id == last
        with TestClient(create_workbench_app(resumed), base_url=BASE) as client:
            for url in ("/api/workbench", "/api/summary", "/api/export", "/api/results/r000002"):
                assert client.get(url, headers=HEADERS).status_code == 401
            new = {"X-Confere-Token": "new-token"}
            assert client.get("/api/summary", headers=new).status_code == 200
    finally:
        resumed.close()


def test_standalone_db_without_binding_cannot_replace_managed_history(space):
    session = completed(space)
    session.close()
    path = session.run / "review.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE run_binding")
    db.close()
    resumed = Session(session.run, (), TOKEN, 8765, True)
    with pytest.raises(ValueError, match="sem vínculo"):
        resumed.open_review(reopening=True)
    assert resumed.review_app is None


def test_configured_limit_cannot_be_silently_relaxed(space, monkeypatch):
    monkeypatch.setenv("CONFERE_MAX_FILE_BYTES", "64")
    session = new_session(space)
    try:
        finish(session, "prepare", "failed")
        assert session.error == "file_limit"
    finally:
        session.close()


def test_limits_cannot_be_raised_in_workbench(monkeypatch):
    from confere.config import Limits
    from confere.workbench_worker import capped_limits

    monkeypatch.setenv("CONFERE_MAX_COLUMNS", "1000")
    monkeypatch.setenv("CONFERE_MAX_FILE_BYTES", "500")
    assert capped_limits().max_columns == Limits().max_columns
    assert capped_limits().max_file_bytes == 500
