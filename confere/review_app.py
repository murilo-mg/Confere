"""Interface de revisão em loopback. Nenhum upload, seleção de caminho ou login remoto."""

import asyncio
import hashlib
import secrets
import sqlite3
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from confere.domain.contracts import Contract, Manifest, Profile, Result, ReviewDecision, Status
from confere.domain.jsonio import PROFILE_BYTES, read_contract, validate_json
from confere.engine import (
    MAX_COMPARE_BYTES,
    MAX_COMPARE_ROWS,
    MAX_COMPARE_VALUES,
    Comparison,
    compare_pair,
)
from confere.export_xlsx import ExportError, export_xlsx
from confere.localio import read_regular
from confere.review_store import ReviewConflict, ReviewLimit, ReviewStore

ASSETS = Path(__file__).with_name("review_ui")
PAGE_SIZE = 25
REF_PAGE = 25
MAX_REQUEST_BYTES = 16 * 1024


def load_review_manifest(path: Path | None) -> Comparison:
    if path is None:
        root = Path(__file__).resolve().parents[1] / "examples" / "pedidos_notas"
        profile = read_contract(Profile, root / "profile.json", max_bytes=PROFILE_BYTES)
        return compare_pair(
            profile, root / "pedidos.csv", root / "notas.csv", run_id="demo-pedidos-v1"
        )
    raw, _ = read_regular(path, MAX_COMPARE_BYTES)
    manifest = validate_json(Manifest, raw, max_bytes=MAX_COMPARE_BYTES)
    rows = manifest.input_rows_left + manifest.input_rows_right
    if (
        rows > MAX_COMPARE_ROWS
        or rows * (len(manifest.profile.keys) + len(manifest.profile.comparisons))
        > MAX_COMPARE_VALUES
        or sum(len(result.evidence) for result in manifest.results) > MAX_COMPARE_VALUES
    ):
        raise ValueError("manifesto excede orçamento da revisão")
    return Comparison(manifest, raw)


class DecisionInput(Contract):
    decision: ReviewDecision
    note: Annotated[str, Field(max_length=2000)] | None = None
    expected_review_id: Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")] | None


def _latest_json(event):
    if event is None:
        return None
    return event.model_dump(mode="json")


def _short(value: str, max_chars: int = 125) -> str:
    return value if len(value) <= max_chars else value[:max_chars] + "…"


def _row(result: Result, event) -> dict:
    return {
        "result_id": result.result_id,
        "key": [_short(value) for value in result.key] if result.key else None,
        "status": result.status.value,
        "left_count": len(result.left),
        "right_count": len(result.right),
        "failed_checks": sum(check.status.value != "matched" for check in result.checks),
        "check_count": len(result.checks),
        "decision": event.decision.value if event else None,
    }


def _references(result: Result, side: Literal["left", "right"], page: int) -> dict:
    records = getattr(result, side)
    selected = records[(page - 1) * REF_PAGE : page * REF_PAGE]
    columns = {record: [] for record in selected}
    for cell in result.evidence:
        if cell.record in columns:
            columns[cell.record].append(cell.column)
    return {
        "total": len(records),
        "page": page,
        "page_size": REF_PAGE,
        "items": [
            dict(row.model_dump(mode="json"), columns=sorted(columns[row])) for row in selected
        ],
    }


def install_boundary(app: FastAPI, token: str, port: int) -> None:
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"

    # Os comandos review e workbench servem apenas em loopback.
    @app.middleware("http")
    async def boundary(request: Request, call_next):
        received = request.headers.get("x-confere-token", "")
        source = request.headers.get("origin")
        same_host = request.headers.get("host") == host
        authorized = secrets.compare_digest(received.encode("utf-8"), token.encode("utf-8"))
        if not same_host or (source is not None and source != origin):
            response = JSONResponse({"detail": "Origem local obrigatória."}, status_code=403)
        elif request.url.path.startswith("/api/") and not authorized:
            response = JSONResponse({"detail": "Sessão local não autorizada."}, status_code=401)
        elif (
            request.url.path.startswith("/api/")
            and request.method not in ("GET", "HEAD", "OPTIONS")
            and source != origin
        ):
            response = JSONResponse({"detail": "Origem local obrigatória."}, status_code=403)
        else:
            try:
                response = await call_next(request)
            except (ValueError, sqlite3.Error, OSError, RecursionError):
                response = JSONResponse({"detail": "Operação local recusada."}, status_code=400)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": (
                    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                    "img-src 'self' data:; base-uri 'none'; "
                    "frame-ancestors 'none'; form-action 'none'"
                ),
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _exc: RequestValidationError):
        return JSONResponse({"detail": "Parâmetros inválidos."}, status_code=422)


def create_review_app(
    comparison: Comparison,
    store: ReviewStore,
    token: str,
    port: int,
    *,
    demo: bool = False,
    retained: bool | None = None,
) -> FastAPI:
    app = FastAPI(title="Confere local", docs_url=None, redoc_url=None, openapi_url=None)
    manifest = comparison.manifest
    results = {result.result_id: result for result in manifest.results}
    if (
        store.run_id != manifest.run_id
        or store.manifest_hash != hashlib.sha256(comparison.payload).hexdigest()
        or store.result_ids != results.keys()
    ):
        raise ValueError("histórico incompatível com execução")
    export_lock = asyncio.Lock()
    install_boundary(app, token, port)
    origin = f"http://127.0.0.1:{port}"

    @app.get("/")
    async def home():
        return FileResponse(ASSETS / "index.html", media_type="text/html")

    @app.get("/app.css")
    async def css():
        return FileResponse(ASSETS / "app.css", media_type="text/css")

    @app.get("/app.js")
    async def js():
        return FileResponse(ASSETS / "app.js", media_type="text/javascript")

    @app.get("/api/summary")
    async def summary():
        data = comparison.summary(show_totals=True)
        latest = store.latest()
        pending = [r for r in manifest.results if r.status is not Status.MATCHED]
        return {
            **data,
            "profile_name": manifest.profile.name,
            "profile_version": manifest.profile.version,
            "left": manifest.left.model_dump(mode="json"),
            "right": manifest.right.model_dump(mode="json"),
            "reviewed_groups": len(latest),
            "pending_groups": len(pending),
            "pending_with_decision": sum(r.result_id in latest for r in pending),
            "investigating_groups": sum(
                r.result_id in latest and latest[r.result_id].decision is ReviewDecision.INVESTIGATE
                for r in pending
            ),
            "persistent": store.persistent if retained is None else retained,
            "demo": demo,
        }

    @app.get("/api/results")
    async def list_results(
        status: Literal[
            "all",
            "pending",
            "matched",
            "divergent",
            "only_left",
            "only_right",
            "duplicate",
            "invalid",
        ] = "all",
        review: Literal[
            "all", "unreviewed", "acknowledged", "investigate", "resolved_externally"
        ] = "all",
        q: Annotated[str, Query(max_length=120)] = "",
        page: Annotated[int, Query(ge=1, le=1000)] = 1,
    ):
        latest = store.latest()
        query = q.strip().casefold()
        selected = []
        for result in manifest.results:
            decision = latest.get(result.result_id)
            if status == "pending" and result.status is Status.MATCHED:
                continue
            if status not in ("all", "pending") and result.status.value != status:
                continue
            if review == "unreviewed" and decision is not None:
                continue
            if review not in ("all", "unreviewed") and (
                decision is None or decision.decision.value != review
            ):
                continue
            if query and not (
                query in result.result_id.casefold()
                or any(query in part.casefold() for part in (result.key or ()))
            ):
                continue
            selected.append(result)
        total = len(selected)
        page = min(page, max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE))
        return {
            "total": total,
            "page": page,
            "page_size": PAGE_SIZE,
            "items": [
                _row(r, latest.get(r.result_id))
                for r in selected[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]
            ],
        }

    @app.get("/api/results/{result_id}")
    async def detail(
        result_id: str,
        left_page: Annotated[int, Query(ge=1, le=1000)] = 1,
        right_page: Annotated[int, Query(ge=1, le=1000)] = 1,
        history_page: Annotated[int, Query(ge=1, le=4000)] = 1,
    ):
        result = results.get(result_id)
        if result is None:
            raise HTTPException(404, "Resultado não encontrado.")
        count, events = store.history(result_id, history_page)
        latest = store.latest().get(result_id)
        return {
            **_row(result, latest),
            "key": result.key,
            "reason": result.reason,
            "checks": [check.model_dump(mode="json") for check in result.checks],
            "left_refs": _references(result, "left", left_page),
            "right_refs": _references(result, "right", right_page),
            "latest_review": _latest_json(latest),
            "history": {
                "total": count,
                "page": history_page,
                "page_size": 10,
                "items": [_latest_json(event) for event in events],
            },
        }

    @app.post("/api/results/{result_id}/review")
    async def add_review(result_id: str, request: Request):
        if result_id not in results:
            raise HTTPException(404, "Resultado não encontrado.")
        if request.headers.get("origin") != origin:
            raise HTTPException(403, "Origem local obrigatória.")
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            raise HTTPException(415, "Use JSON.")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_REQUEST_BYTES:
                raise HTTPException(413, "Decisão excede o limite.")
            body.extend(chunk)
        try:
            data = validate_json(DecisionInput, bytes(body), max_bytes=MAX_REQUEST_BYTES)
            note = data.note.strip() if data.note else None
            if note and any(
                (ord(char) < 32 and char not in "\n\r\t") or ord(char) in (0xFFFE, 0xFFFF)
                for char in note
            ):
                raise HTTPException(422, "Remova caracteres incompatíveis com XLSX da nota.")
            event = store.add(result_id, data.decision, note or None, data.expected_review_id)
        except sqlite3.Error as exc:
            if getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL:
                raise HTTPException(507, "Espaço insuficiente. Decisão não salva.") from exc
            raise
        except ReviewConflict as exc:
            raise HTTPException(409, "A decisão mudou. Reabra o resultado.") from exc
        except ReviewLimit as exc:
            raise HTTPException(409, "Histórico excede orçamento local.") from exc
        except ValueError as exc:
            raise HTTPException(422, "Decisão inválida.") from exc
        return _latest_json(event)

    @app.get("/api/export")
    async def export():
        if export_lock.locked():
            raise HTTPException(409, "Já existe uma exportação em andamento.")
        async with export_lock:
            # Snapshot de eventos e offload do XLSX: a revisão continua responsiva.
            events = store.events()
            try:
                payload = await run_in_threadpool(
                    export_xlsx, manifest, events, store.manifest_hash
                )
            except ExportError as exc:
                raise HTTPException(422, str(exc)) from exc
        return Response(
            payload,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="confere-relatorio.xlsx"'},
        )

    return app


def serve_review(path: Path | None, db: Path | None, port: int) -> None:
    import uvicorn

    if not 1024 <= port <= 65535:
        raise ValueError("porta local deve estar entre 1024 e 65535")
    comparison = load_review_manifest(path)
    token = secrets.token_urlsafe(32)
    store = ReviewStore(
        comparison.manifest.run_id,
        hashlib.sha256(comparison.payload).hexdigest(),
        {r.result_id for r in comparison.manifest.results},
        db,
    )
    try:
        app = create_review_app(comparison, store, token, port, demo=path is None)
        print(f"Abra no navegador local: http://127.0.0.1:{port}/#token={token}", flush=True)
        print("Não compartilhe este endereço. Ctrl+C encerra a sessão.", flush=True)
        uvicorn.run(
            app,
            host="127.0.0.1",
            port=port,
            access_log=False,
            log_level="warning",
            proxy_headers=False,
            limit_concurrency=8,
        )
    finally:
        store.close()
