# Manual de desenvolvimento — estado atual

O Dia 1 é uma fundação, não um sistema que já confere planilhas.

Na raiz do repositório, com Python 3.12 ou 3.13 e uv:

```bash
uv sync --locked --all-groups
uv run --locked --all-groups python -m pytest -q --cov=confere --cov-branch --cov-fail-under=80
uv run --locked --all-groups ruff check confere scripts tests
uv run --locked --all-groups ruff format --check confere scripts tests
uv lock --check
uv audit --locked
```

O ambiente local não precisa de conta, banco ou chave de IA. Para iniciar a página
de estado: `uv run --locked uvicorn confere.main:app --host 127.0.0.1 --port 8000`.
Abra http://127.0.0.1:8000; `/healthz` retorna estado e versão.
Não exponha esse servidor para receber arquivos.

Valide a configuração: `uv run --locked python -m confere validate profile examples/pedidos_notas/profile.json`.
Valide um manifesto JSON existente: `uv run --locked python -m confere validate manifest caminho.json`.
A CLI retorna 0 para válido, 1 para erro, sem imprimir conteúdo rejeitado.
Gere o esquema: `uv run --locked python -m confere schema profile`.
Gere quatro XLSX sintéticos: `uv run --locked --all-groups python scripts/generate_xlsx_examples.py`.

## Manutenção

Atualize README/CHANGELOG/arquitetura/segurança e o documento do dia na mesma
mudança que modificar comportamento. Mantenha decisões anteriores identificadas
como históricas, testes e gabaritos independentes atualizados.
Não versionar documentos reais, credenciais, bancos, arquivos temporários ou
exportações. A documentação é mantida junto ao código, não por sincronização
automática de texto; revisão e CI são parte do fluxo de cada mudança.
