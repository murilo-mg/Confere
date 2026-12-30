"""Sessão local unificada: prévia, confirmação, worker, revisão e retenção."""

import hashlib
import json
import secrets
import sqlite3
import subprocess
import sys
from pathlib import Path
from threading import RLock, Thread

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

from confere.localio import read_regular
from confere.review_app import create_review_app, install_boundary, load_review_manifest
from confere.review_store import ReviewStore
from confere.workbench_worker import read_report, verify_result, worker_env
from confere.workspace import RUN_ID, Workspace, private_file, retained_digest

ASSETS = Path(__file__).with_name("workbench_ui")
WALL_SECONDS = 60
DB_BYTES = 24 * 1024 * 1024


class Session:
    def __init__(self, run: Path, inputs: tuple[Path, ...], token: str, port: int, keep: bool):
        self.run = run
        self.inputs = tuple(path.absolute() for path in inputs)
        self.token, self.port, self.keep = token, port, keep
        self.lock = RLock()
        self.state = "idle"
        self.report: dict | None = None
        self.error: str | None = None
        self.position: dict = {}
        self.process: subprocess.Popen | None = None
        self.thread: Thread | None = None
        self.cancelled = False
        self.store: ReviewStore | None = None
        self.review_app: FastAPI | None = None

    def status(self) -> dict:
        with self.lock:
            return {
                "state": self.state,
                "report": self.report,
                "error": self.error,
                "position": self.position,
                "keep": self.keep,
                "run_id": self.run.name.removeprefix("run-"),
            }

    def start(self, stage: str, *, confirm_identical: bool = False) -> None:
        with self.lock:
            if (stage, self.state) not in (("prepare", "idle"), ("compare", "prepared")):
                raise ValueError("etapa não disponível")
            if (
                stage == "compare"
                and self.report
                and not confirm_identical
                and self.report["left"]["source"]["sha256"]
                == self.report["right"]["source"]["sha256"]
            ):
                raise ValueError("confirme explicitamente as fontes idênticas")
            self.state = "preparing" if stage == "prepare" else "comparing"
            self.thread = Thread(target=self._execute, args=(stage,), daemon=False)
            try:
                self.thread.start()
            except RuntimeError:
                self.state, self.error = "failed", "worker_failed"
                self.thread = None
                raise ValueError("não foi possível iniciar a etapa") from None

    def _error_code(self) -> str:
        try:
            raw, _ = read_regular(self.run / "error.json", 256)
            data = json.loads(raw)
            code = data["code"]
            position = {}
            if data.get("side") in ("left", "right"):
                position["side"] = data["side"]
            for field in ("row", "column"):
                value = data.get(field)
                if type(value) is int and 1 <= value <= 1048576:
                    position[field] = value
            with self.lock:
                self.position = position
            if isinstance(code, str) and code.isascii() and code.replace("_", "").isalnum():
                return code[:64]
        except (ValueError, OSError, KeyError, TypeError):
            pass
        return "worker_failed"

    def _execute(self, stage: str) -> None:
        code = None
        prepared = None
        try:
            if stage == "compare" and read_report(self.run) != self.report:
                code = "preview_changed"
                return
            with self.lock:
                if self.cancelled:
                    return
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-B",
                        "-m",
                        "confere.workbench_worker",
                        stage,
                        str(self.run),
                        *(str(path) for path in self.inputs),
                    ],
                    cwd=Path(__file__).resolve().parents[1],
                    env=worker_env(self.run),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    close_fds=True,
                    start_new_session=True,
                )
                self.process = process
            try:
                result = process.wait(timeout=WALL_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                code = "timeout"
                return
            with self.lock:
                self.process = None
                if self.cancelled:
                    return
                if result:
                    code = self._error_code()
                    return
                # A publicação e validação final não são interrompidas por cancelar.
                self.state = "finalizing"
            if stage == "prepare":
                prepared = read_report(self.run)
            else:
                self.open_review()
        except (OSError, ValueError, RuntimeError, MemoryError, RecursionError, sqlite3.Error):
            code = "worker_failed"
        finally:
            with self.lock:
                self.process = None
                if self.cancelled:
                    self.state = "cancelled"
                elif code:
                    self.error, self.state = code, "failed"
                elif prepared is not None:
                    self.report, self.state = prepared, "prepared"

    def open_review(self, *, reopening: bool = False) -> None:
        comparison = load_review_manifest(self.run / "result.manifest.json")
        report = read_report(self.run)
        if not reopening and report != self.report:
            raise ValueError("prévia alterada durante a comparação")
        verify_result(comparison.manifest, report)
        if comparison.manifest.run_id != self.run.name.removeprefix("run-"):
            raise ValueError("identidade da execução mudou")
        digest = hashlib.sha256(comparison.payload).hexdigest()
        if reopening and (
            retained_digest(self.run) != digest or not (self.run / "review.sqlite").is_file()
        ):
            raise ValueError("resultado retido ou histórico não corresponde à execução")
        store = ReviewStore(
            comparison.manifest.run_id,
            digest,
            {result.result_id for result in comparison.manifest.results},
            self.run / "review.sqlite",
            max_db_bytes=DB_BYTES,
            bound_report_hash=hashlib.sha256(
                json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
        )
        try:
            app = create_review_app(comparison, store, self.token, self.port, retained=self.keep)
            if self.keep and not (self.run / "retained").exists():
                private_file(self.run / "retained", f"confere-retained-v1\n{digest}\n".encode())
        except BaseException:
            store.close()
            raise
        with self.lock:
            self.store, self.review_app, self.report = store, app, report
            self.state = "ready"

    def cancel(self) -> None:
        with self.lock:
            if self.state not in ("preparing", "comparing"):
                raise ValueError("não há worker cancelável")
            self.cancelled = True
            if self.process is not None:
                self.process.kill()

    def close(self) -> None:
        with self.lock:
            if self.state in ("preparing", "comparing"):
                self.cancel()
            thread = self.thread
        if thread is not None:
            thread.join()
        if self.store is not None:
            self.store.close()


def create_workbench_app(session: Session) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    install_boundary(app, session.token, session.port)

    @app.get("/setup")
    async def setup():
        return FileResponse(ASSETS / "index.html", media_type="text/html")

    @app.get("/setup.css")
    async def css():
        return FileResponse(ASSETS / "setup.css", media_type="text/css")

    @app.get("/setup.js")
    async def js():
        return FileResponse(ASSETS / "setup.js", media_type="text/javascript")

    @app.get("/api/workbench")
    async def status():
        return session.status()

    @app.post("/api/workbench/{action}")
    async def operate(action: str, request: Request):
        if (
            request.headers.get("content-length", "0") != "0"
            or "transfer-encoding" in request.headers
        ):
            raise HTTPException(400, "A operação não recebe dados no corpo.")
        try:
            if action == "cancel":
                session.cancel()
            elif action in ("prepare", "compare"):
                session.start(
                    action,
                    confirm_identical=(request.headers.get("x-confere-confirm-identical") == "yes"),
                )
            else:
                raise HTTPException(404, "Operação desconhecida.")
        except ValueError as exc:
            raise HTTPException(409, "Etapa não disponível.") from exc
        return session.status()

    async def review_or_setup(scope, receive, send):
        with session.lock:
            review = session.review_app
        if review is not None:
            await review(scope, receive, send)
        elif scope["path"] == "/":
            await RedirectResponse("/setup")(scope, receive, send)
        else:
            await JSONResponse({"detail": "Resultado indisponível."}, status_code=404)(
                scope, receive, send
            )

    app.mount("/", review_or_setup)
    return app


def serve_workbench(
    root: Path,
    inputs: tuple[Path, Path, Path] | None,
    resume: str | None,
    keep: bool,
    port: int,
) -> None:
    import uvicorn

    if not 1024 <= port <= 65535:
        raise ValueError("porta local inválida")
    if resume is not None and (not RUN_ID.fullmatch(resume) or inputs is not None or keep):
        raise ValueError("retomada inválida")
    if resume is None and inputs is None:
        raise ValueError("informe o perfil e as duas fontes")
    with Workspace(root) as workspace:
        workspace.purge_expired()
        run = workspace.path(resume) if resume else workspace.create()
        if resume and not any(
            item["run_id"] == resume and item["retained"] for item in workspace.list()
        ):
            raise ValueError("execução não retida")
        token = secrets.token_urlsafe(32)
        session = Session(run, inputs or (), token, port, keep or resume is not None)
        try:
            if resume:
                session.open_review(reopening=True)
            app = create_workbench_app(session)
            print(f"Abra: http://127.0.0.1:{port}/setup#token={token}", flush=True)
            print("Sessão local. Ctrl+C encerra. Não compartilhe o endereço.", flush=True)
            uvicorn.run(
                app,
                host="127.0.0.1",
                port=port,
                access_log=False,
                log_level="warning",
                proxy_headers=False,
                limit_concurrency=8,
                ws="none",
            )
        finally:
            session.close()
            if not resume and not (keep and session.state == "ready"):
                workspace.remove(run.name.removeprefix("run-"))
