import hashlib
from contextlib import closing
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from confere.domain.contracts import ReviewDecision
from confere.engine import compare_pair
from confere.export_xlsx import ExportError, _text, export_xlsx
from confere.review_app import create_review_app, load_review_manifest
from confere.review_store import ReviewConflict, ReviewLimit, ReviewStore

TOKEN = "synthetic-token"
BASE = "http://127.0.0.1:8765"
HEADERS = {"X-Confere-Token": TOKEN}
POST = {**HEADERS, "Origin": BASE}


@pytest.fixture
def comparison():
    return load_review_manifest(None)


def store_for(comparison, path=None):
    return ReviewStore(
        comparison.manifest.run_id,
        hashlib.sha256(comparison.payload).hexdigest(),
        {r.result_id for r in comparison.manifest.results},
        path,
    )


@pytest.fixture
def store(comparison):
    item = store_for(comparison)
    yield item
    item.close()


@pytest.fixture
def client(comparison, store):
    app = create_review_app(comparison, store, TOKEN, 8765, demo=True)
    with TestClient(app, base_url=BASE) as c:
        yield c


def test_review_history_is_separate_and_persists(comparison, tmp_path):
    path = tmp_path / "reviews.sqlite"
    store = store_for(comparison, path)
    original = comparison.payload
    event = store.add("r000002", ReviewDecision.INVESTIGATE, "Verificar", None)
    assert store.latest()["r000002"] == event
    with pytest.raises(ReviewConflict):
        store.add("r000002", ReviewDecision.ACKNOWLEDGED, None, None)
    new = store.add("r000002", ReviewDecision.RESOLVED_EXTERNALLY, "Resolvido", event.review_id)
    assert event != new and store.events() == (event, new)
    assert comparison.payload == original
    assert comparison.manifest.results[1].status.value == "divergent"
    store.close()
    reopened = store_for(comparison, path)
    assert reopened.history("r000002", 1)[1] == (new, event)
    assert reopened.latest()["r000002"] == new
    reopened.close()
    assert path.stat().st_mode & 0o777 == 0o600
    other = ReviewStore(comparison.manifest.run_id, "b" * 64, {"r000002"}, path)
    assert other.events() == ()
    other.close()


def test_review_database_paths(comparison, tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir(mode=0o775)
    shared.chmod(0o775)
    with pytest.raises(ValueError, match="privado"):
        store_for(comparison, shared / "reviews.sqlite")
    target = tmp_path / "plain.sqlite"
    target.write_bytes(b"not a database")
    target.chmod(0o644)
    with pytest.raises(ValueError, match="privado"):
        store_for(comparison, target)
    link = tmp_path / "link.sqlite"
    link.symlink_to(target)
    with pytest.raises(ValueError):
        store_for(comparison, link)
    unrelated = tmp_path / "unrelated.sqlite"
    import sqlite3

    with closing(sqlite3.connect(unrelated)) as db, db:
        db.execute("CREATE TABLE example (x)")
    unrelated.chmod(0o600)
    with pytest.raises(ValueError, match="não pertence"):
        store_for(comparison, unrelated)


def test_review_budget_and_unknown_result(store, monkeypatch):
    import confere.review_store as module

    with pytest.raises(ValueError, match="desconhecido"):
        store.add("unknown", ReviewDecision.ACKNOWLEDGED, None, None)
    monkeypatch.setattr(module, "MAX_EVENTS", 1)
    first = store.add("r000001", ReviewDecision.ACKNOWLEDGED, None, None)
    with pytest.raises(ReviewLimit):
        store.add("r000001", ReviewDecision.INVESTIGATE, None, first.review_id)
    assert len(store.events()) == 1
    monkeypatch.setattr(module, "MAX_EVENT_BYTES", 1)
    with pytest.raises(ReviewLimit):
        store.events()


def test_api_boundary_and_assets(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Resultados da conferência" in r.text
    assert "'unsafe-inline'" not in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    assert client.get("/app.js").status_code == 200
    assert client.get("/app.css").status_code == 200
    assert client.get("/api/summary").status_code == 401
    assert client.get("/api/summary", headers={"X-Confere-Token": "wrong"}).status_code == 401
    assert (
        client.get("/api/summary", headers={**HEADERS, "Host": "hostile.example"}).status_code
        == 403
    )
    assert (
        client.get(
            "/api/summary", headers={**HEADERS, "Origin": "https://hostile.example"}
        ).status_code
        == 403
    )
    assert client.get("/docs").status_code == 404
    assert client.post("/upload", content=b"test").status_code == 404


def test_api_summary_and_filters(client):
    data = client.get("/api/summary", headers=HEADERS).json()
    assert data["result_groups"] == 7 and data["pending_groups"] == 5
    assert data["pending_with_decision"] == 0
    assert data["demo"] and not data["persistent"]
    assert data["decimal_totals"]["valor"]["difference"] == "25.00"
    assert client.get("/api/results?status=pending", headers=HEADERS).json()["total"] == 5
    assert client.get("/api/results?status=duplicate", headers=HEADERS).json()["total"] == 1
    data = client.get("/api/results?q=002", headers=HEADERS).json()
    assert data["total"] == 1 and data["items"][0]["key"] == ["002"]
    assert client.get("/api/results?q=nomatch", headers=HEADERS).json()["items"] == []
    assert client.get("/api/results?page=999", headers=HEADERS).json()["page"] == 1
    assert client.get("/api/results?status=nope", headers=HEADERS).status_code == 422
    detail = client.get("/api/results/r000002", headers=HEADERS).json()
    assert detail["checks"][0]["difference"] == "25.00"
    assert detail["left_refs"]["items"][0]["row"] == 3
    assert detail["left_refs"]["items"][0]["columns"] == [1, 2]
    assert client.get("/api/results/unknown", headers=HEADERS).status_code == 404


def test_api_review_post_conflict_and_validation(client):
    path = "/api/results/r000002/review"
    body = {"decision": "investigate", "note": "=1+1", "expected_review_id": None}
    assert client.post(path, json=body, headers=HEADERS).status_code == 403
    assert (
        client.post(path, json=body, headers={**POST, "Origin": "https://bad.test"}).status_code
        == 403
    )
    assert client.post(path, content="text", headers=POST).status_code == 415
    assert (
        client.post(
            path, content=b"x" * 17000, headers={**POST, "Content-Type": "application/json"}
        ).status_code
        == 413
    )
    assert client.post(path, json={**body, "extra": "unknown"}, headers=POST).status_code == 422
    assert client.post(path, json={**body, "decision": "nope"}, headers=POST).status_code == 422
    duplicate = '{"decision":"investigate","decision":"acknowledged","expected_review_id":null}'
    assert (
        client.post(
            path, content=duplicate, headers={**POST, "Content-Type": "application/json"}
        ).status_code
        == 422
    )
    response = client.post(path, json=body, headers=POST)
    assert response.status_code == 200
    event = response.json()
    assert event["decision"] == "investigate"
    assert client.post(path, json=body, headers=POST).status_code == 409
    data = client.get("/api/results?review=investigate", headers=HEADERS).json()
    assert data["total"] == 1 and data["items"][0]["status"] == "divergent"
    assert client.get("/api/summary", headers=HEADERS).json()["pending_with_decision"] == 1
    detail = client.get("/api/results/r000002", headers=HEADERS).json()
    assert detail["latest_review"]["review_id"] == event["review_id"]
    assert detail["history"]["total"] == 1
    response = client.get("/api/export", headers=HEADERS)
    assert response.status_code == 200
    book = load_workbook(BytesIO(response.content), read_only=True)
    assert book.sheetnames == [
        "Execução",
        "Chaves",
        "Regras",
        "Grupos",
        "Verificações",
        "Evidências",
        "Revisões",
    ]
    note = list(book["Revisões"].rows)[1][-1]
    assert note.value == "=1+1" and note.data_type == "s"
    row = list(book["Verificações"].rows)[2]
    assert row[6].value == "25.00" and row[6].data_type == "s"
    book.close()


def test_literal_keys_and_exact_export(comparison, tmp_path):
    source1 = tmp_path / "a.csv"
    source2 = tmp_path / "b.csv"
    profile = comparison.manifest.profile
    source1.write_text(
        "Pedido;Valor previsto;Nota\n=2+2;9999999999999999,99999999;A\nhttps://example.test;1;B\n"
    )
    source2.write_text(
        "Referencia;Valor cobrado;Nota\n=2+2;9999999999999999,99999998;A\nhttps://example.test;1;B\n"
    )
    c = compare_pair(profile, source1, source2)
    raw = export_xlsx(c.manifest, (), hashlib.sha256(c.payload).hexdigest())
    book = load_workbook(BytesIO(raw), read_only=False)
    for row in list(book["Grupos"].rows)[1:]:
        assert row[2].data_type == "s"
        assert row[2].hyperlink is None
        assert row[2].value in ("=2+2", "https://example.test")
    checks = list(book["Verificações"].rows)
    assert checks[1][4].value == "9999999999999999.99999999"
    assert checks[1][6].value == "-0.00000001"
    assert checks[1][4].data_type == "s"
    assert all(cell.data_type != "f" for sheet in book for row in sheet.rows for cell in row)
    book.close()


def test_text_cannot_silently_truncate_or_emit_invalid_xml():
    for value in ("x" * 32768, "🙂" * 16384, "bad\x01"):
        with pytest.raises(ExportError):
            _text(value)
    assert _text("=1+1") == "=1+1"


def test_manifest_reopen_and_reference_pagination(comparison, tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    a.write_text("Pedido;Valor previsto;Nota\n" + "A;1;A\n" * 56)
    b.write_text("Referencia;Valor cobrado;Nota\n" + "A;1;B\n" * 28)
    c = compare_pair(comparison.manifest.profile, a, b)
    manifest = tmp_path / "manifest.json"
    manifest.write_bytes(c.payload)
    loaded = load_review_manifest(manifest)
    assert loaded.manifest == c.manifest
    store = store_for(loaded)
    try:
        with TestClient(create_review_app(loaded, store, TOKEN, 8765), base_url=BASE) as client:
            detail = client.get(
                "/api/results/r000001?left_page=3&right_page=2", headers=HEADERS
            ).json()
            assert detail["left_refs"]["total"] == 56 and len(detail["left_refs"]["items"]) == 6
            assert detail["right_refs"]["total"] == 28 and len(detail["right_refs"]["items"]) == 3
            assert detail["checks"] == []
    finally:
        store.close()


def test_results_pagination_and_preview_bounds(comparison, tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    a.write_text("Pedido;Valor previsto;Nota\n" + "".join(f"K{i:02};1;A\n" for i in range(40)))
    b.write_text("Referencia;Valor cobrado;Nota\n" + "".join(f"K{i:02};1;B\n" for i in range(40)))
    c = compare_pair(comparison.manifest.profile, a, b)
    store = store_for(c)
    try:
        with TestClient(create_review_app(c, store, TOKEN, 8765), base_url=BASE) as client:
            first = client.get("/api/results", headers=HEADERS).json()
            second = client.get("/api/results?page=2", headers=HEADERS).json()
            assert first["total"] == second["total"] == 40
            assert len(first["items"]) == 25 and len(second["items"]) == 15
            assert {item["result_id"] for item in first["items"]}.isdisjoint(
                item["result_id"] for item in second["items"]
            )
            assert client.get("/api/results?status=pending", headers=HEADERS).json()["total"] == 0
    finally:
        store.close()


def test_review_store_association_and_two_connections(comparison, tmp_path):
    path = tmp_path / "both.sqlite"
    a = store_for(comparison, path)
    b = store_for(comparison, path)
    try:
        event = a.add("r000002", ReviewDecision.INVESTIGATE, None, None)
        with pytest.raises(ReviewConflict):
            b.add("r000002", ReviewDecision.ACKNOWLEDGED, None, None)
        b.add("r000002", ReviewDecision.ACKNOWLEDGED, None, event.review_id)
        assert len(a.events()) == 2
    finally:
        a.close()
        b.close()
    wrong = ReviewStore(comparison.manifest.run_id, "0" * 64, {"r000002"})
    try:
        with pytest.raises(ValueError, match="incompatível"):
            create_review_app(comparison, wrong, TOKEN, 8765)
    finally:
        wrong.close()


def test_export_invalid_hash_and_review_association(comparison, store):
    with pytest.raises(ExportError, match="hash"):
        export_xlsx(comparison.manifest, (), "not-hash")
    event = store.add("r000002", ReviewDecision.INVESTIGATE, None, None)
    with pytest.raises(ExportError, match="incompatível"):
        export_xlsx(comparison.manifest, (event, event), store.manifest_hash)


def test_export_snapshot_and_concurrency(comparison, store, monkeypatch):
    import asyncio

    from httpx2 import ASGITransport, AsyncClient

    import confere.review_app as module

    async def scenario():
        started = asyncio.Event()
        release = asyncio.Event()

        async def hold(_fn, _manifest, events, _digest):
            assert events == ()
            started.set()
            await release.wait()
            return b"synthetic"

        monkeypatch.setattr(module, "run_in_threadpool", hold)
        app = create_review_app(comparison, store, TOKEN, 8765)
        async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as client:
            task = asyncio.create_task(client.get("/api/export", headers=HEADERS))
            await asyncio.wait_for(started.wait(), 2)
            try:
                assert (await client.get("/api/export", headers=HEADERS)).status_code == 409
                body = {
                    "decision": "investigate",
                    "note": "during export",
                    "expected_review_id": None,
                }
                response = await client.post("/api/results/r000002/review", json=body, headers=POST)
                assert response.status_code == 200
            finally:
                release.set()
                result = await asyncio.wait_for(task, 2)
            assert result.content == b"synthetic"

    asyncio.run(scenario())


@pytest.mark.parametrize("char", ["\ufffe", "\uffff", "\u0001"])
def test_unexportable_note_never_blocks_later_download(client, store, char):
    url = "/api/results/r000002/review"
    body = {"decision": "investigate", "note": "Verificar" + char, "expected_review_id": None}
    response = client.post(url, headers=POST, json=body)
    assert response.status_code == 422
    assert store.events() == ()
    assert client.get("/api/export", headers=HEADERS).status_code == 200
