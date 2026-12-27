"""Servidor inicial: sem upload e sem processamento de dados reais."""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from confere import __version__
from confere.config import Limits


def create_app() -> FastAPI:
    Limits.from_env()  # Falhar cedo diante de configuração inválida.
    app = FastAPI(
        title="Confere", version=__version__, docs_url=None, redoc_url=None, openapi_url=None
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'none'"
        )
        return response

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        return """<!doctype html>
<html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Confere</title>
<style>
body{font:16px system-ui,sans-serif;color:#152b26;background:#f4f7f6;margin:0}
main{max-width:680px;margin:8vh auto;padding:32px}h1{color:#147d61;font-size:40px}
article{background:white;border:1px solid #dce5e1;border-radius:14px;padding:24px}
a{color:#12634d}a:focus-visible{outline:3px solid #147d61;outline-offset:4px}
</style>
<main><h1>confere.</h1><article><h2>Motor local em desenvolvimento</h2>
<p>A conferência e a revisão estão disponíveis via CLI local (compare e review). Upload e
processamento remoto ainda não estão habilitados.</p>
<p><a href="/healthz">Verificar estado do serviço</a></p></article></main>
</html>"""

    return app


app = create_app()
