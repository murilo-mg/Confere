"""Gera prévia HTML autônoma APENAS com o corpus sintético versionado."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from httpx2 import ASGITransport, AsyncClient

from confere.review_app import ASSETS, create_review_app, load_review_manifest
from confere.review_store import ReviewStore

SHIM = """
const preview = __PAYLOAD__;
window.fetch = async (path, options={}) => {
  const url = new URL(path, "https://demo.invalid");
  const jsonResponse = (body,status=200) => new Response(JSON.stringify(body),{
    status,headers:{"Content-Type":"application/json"}
  });
  if (url.pathname === "/api/summary") return jsonResponse(preview.summary);
  if (url.pathname === "/api/results") {
    const status=url.searchParams.get("status")||"all";
    const review=url.searchParams.get("review")||"all";
    const q=(url.searchParams.get("q")||"").trim().toLowerCase();
    const rows=preview.rows.filter(r => (
      (status==="all" || (status==="pending"?r.status!=="matched":r.status===status)) &&
      (review==="all" || (review==="unreviewed"?!r.decision:r.decision===review)) &&
      (!q || r.result_id.toLowerCase().includes(q) ||
        (r.key||[]).some(k=>k.toLowerCase().includes(q)))
    ));
    const page=Math.min(Number(url.searchParams.get("page")||1),
      Math.max(1,Math.ceil(rows.length/25)));
    return jsonResponse({total:rows.length,page,page_size:25,
      items:rows.slice((page-1)*25,page*25)});
  }
  const parts=url.pathname.split("/");
  const detail=preview.details[parts[3]];
  if (detail && parts[4]==="review" && options.method==="POST") {
    const body=JSON.parse(options.body);
    if ((detail.latest_review?.review_id||null)!==body.expected_review_id)
      return jsonResponse({detail:"Decisão mudou."},409);
    const event={review_id:"demo-"+Date.now(),result_id:detail.result_id,
      run_id:preview.summary.run_id,created_at:new Date().toISOString(),
      decision:body.decision,note:body.note};
    detail.latest_review=event; detail.decision=event.decision;
    detail.history.items.unshift(event); detail.history.total++;
    preview.rows.find(r=>r.result_id===detail.result_id).decision=event.decision;
    preview.summary.reviewed_groups=preview.rows.filter(r=>r.decision).length;
    preview.summary.pending_with_decision=preview.rows.filter(r=>r.status!=="matched"&&r.decision).length;
    preview.summary.investigating_groups=preview.rows.filter(r=>r.status!=="matched"&&r.decision==="investigate").length;
    return jsonResponse(event);
  }
  if (detail) return jsonResponse(detail);
  return jsonResponse({detail:"Disponível apenas no aplicativo local."},404);
};
"""


async def build() -> str:
    comparison = load_review_manifest(None)
    store = ReviewStore(
        comparison.manifest.run_id,
        hashlib.sha256(comparison.payload).hexdigest(),
        {r.result_id for r in comparison.manifest.results},
    )
    try:
        app = create_review_app(comparison, store, "demo", 8765, demo=True)
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://127.0.0.1:8765",
            headers={"X-Confere-Token": "demo"},
        ) as client:
            summary = (await client.get("/api/summary")).raise_for_status().json()
            rows = (await client.get("/api/results")).raise_for_status().json()["items"]
            details = {
                row["result_id"]: (await client.get("/api/results/" + row["result_id"]))
                .raise_for_status()
                .json()
                for row in rows
            }
    finally:
        store.close()
    payload = json.dumps({"summary": summary, "rows": rows, "details": details}, ensure_ascii=True)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    html = (ASSETS / "index.html").read_text()
    css = (ASSETS / "app.css").read_text()
    js = (ASSETS / "app.js").read_text()
    # A prévia não possui autenticação, servidor, DB ou exportação de decisões.
    js = js.replace("state.token=tokenFromLocation();", 'state.token="demo";')
    js = js.replace(
        '$("focus-queue").disabled=false;$("export").disabled=false;',
        '$("focus-queue").disabled=false;$("export").disabled=true;'
        '$("export").textContent="Exportação no app local";',
    )
    html = html.replace('<link rel="stylesheet" href="/app.css">', f"<style>{css}</style>")
    html = html.replace('<script src="/app.js" defer></script>', "")
    html = html.replace("Aguardando sessão", "Prévia fictícia")
    html = html.replace(
        '<div class="workspace">',
        '<div class="workspace"><div class="notice" '
        'role="note">Prévia interativa: dados fictícios; decisões simuladas, '
        "sem armazenamento. Exportação disponível no Confere local.</div>",
    )
    return html.replace(
        "</body>", f"<script>{SHIM.replace('__PAYLOAD__', payload)}\n{js}</script></body>"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(build())
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(result)
