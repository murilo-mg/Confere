#!/usr/bin/env bash
# Verificação local. Não instala pacotes npm, não usa planilhas próprias e não faz push.
set -euo pipefail
cd "$(dirname "$0")/.."
uv lock --check
uv sync --locked --all-groups
.venv/bin/ruff check confere scripts tests
.venv/bin/ruff format --check confere scripts tests
for file in confere/{workbench_ui/setup,review_ui/app}.js scripts/smoke_workbench.mjs; do
  node --check "$file"
done
node scripts/test_setup.mjs
.venv/bin/python -m pytest -q --cov=confere --cov-branch --cov-fail-under=80
status=0
uv audit --locked || status=1
if [[ -n "${DISPLAY:-}" ]]; then
  timeout 30s .venv/bin/python -m scripts.smoke_launcher || status=1
elif command -v xvfb-run >/dev/null; then
  timeout 30s xvfb-run -a .venv/bin/python -m scripts.smoke_launcher || status=1
else
  echo 'Tk pendente. Use uma sessão gráfica ou Xvfb.' >&2
  status=1
fi
pw="${1:-}"
if [[ -z "$pw" ]]; then
  pw=$(node -p 'require.resolve("playwright/package.json")' 2>/dev/null || true)
  if [[ -n "$pw" ]]; then pw="$(dirname "$pw")/index.mjs"; fi
fi
if [[ -f "$pw" ]]; then
  CONFERE_SMOKE_PYTHON="$PWD/.venv/bin/python" node scripts/smoke_workbench.mjs "$pw" || status=1
else
  echo 'Chromium pendente. Informe o caminho para playwright/index.mjs conforme o manual.' >&2
  status=1
fi
if command -v soffice >/dev/null; then
  .venv/bin/python -m scripts.check_libreoffice || status=1
else
  echo 'LibreOffice indisponível. Ensaio de interoperabilidade pendente.' >&2
  status=1
fi
exit "$status"
