# Revisão e evidências — Dias 5 e 6

Data: 29/12/2026. Base Git: 7f808ef755f857b5738998e704ec329057a00fac.
Sem commit/push nesta entrega; patch local. Sem alterações em pyproject/uv.lock.

## Segunda revisão

O patch inicial, com SHA-256
`43511ce6a4c9c7ced6ecbfe4da8126c34cf6e2b9225e382b0ae0fa22c22fe459`,
foi aplicado a uma cópia limpa. A suíte original passou em 268 casos (88,92%).
Sete dos primeiros oito novos casos falharam antes das correções. Foram
adicionados 13 testes no total nesta revisão.

| Cenário reproduzido | Correção ou critério observado |
|---|---|
| Histórico temporário aparecia como salvo | A resposta da bancada indica a retenção escolhida pelo operador. |
| Prévia trocada após exibição | Conferência da prévia no processo principal antes e depois do worker. |
| Banco de outra execução, vazio ou com decisões, era aceito | Banco dedicado registra execução, manifesto e resumo da prévia. A reabertura verifica também integridade SQLite e recusa banco sem vínculo. |
| Marcador de retenção incompleto impedia novas execuções | Listagem sinaliza `invalid_retention` e impede retomada daquele item. Um marcador de propriedade inválido continua bloqueando exclusões. |
| Falta de espaço mascarada por segundo rollback | Confere transação ativa e preserva SQLITE_FULL. A API responde 507 e as decisões anteriores são reabertas. |
| ID de retomada vazio iniciava sessão | Validação antes de criar diretório. Exclusão também requer ID válido. |

A bancada também respeita limites de ingestão menores do ambiente, mantém os
tetos padrão e preserva limites de recursos herdados mais restritos. Sessões
retomadas recusam o token antigo. Teste JavaScript isolado com DOM simulado
exercitou falha de consulta, nova tentativa, confirmação e ordem de respostas
depois do cancelamento. O verificador do XLSX do teste Playwright foi exercitado
diretamente com relatório sintético em arquivo sem extensão. Esses ensaios
não substituem o navegador.

## Testes da versão revisada

- Python 3.12.3 e 3.12.16, com SQLite 3.45.1 e 3.55.0, respectivamente.
  Em cada ambiente passaram 281 testes, com cobertura de linhas e ramos de 88,96%
  (piso 80%). Inclui suíte anterior e 29 casos novos,
  com subprocessos reais e testes de API ASGI sem servidor externo.
- Ruff check/format e Node --check para os novos scripts: aprovados.
- `uv lock --check --offline`: 34 pacotes resolvidos, lock consistente.
- A execução ASGI usou um harness de teste temporário com pipe de wakeup
  do event loop. O ambiente de execução bloqueia socket send, inclusive
  socketpair local; TestClient padrão fica aguardando. Não houve alteração
  de produção ou bypass de rede. Em Linux normal e CI, executar pytest
  convencional conforme o manual.
- Testados: confirmação obrigatória por estado, token e origem inválidos,
  alterações após prévia em perfil/A/B, cabeçalho inválido, ZIP truncado,
  timeout e cancelamento, reabertura e preservação de decisões, alteração
  do manifesto, concorrência, quota e expiração, symlink e diretório não
  gerenciado, descarte temporário/CLI, exportação/releitura XLSX.
- A tentativa de `uv audit --locked` parou na resolução DNS de api.osv.dev.
  Python 3.13 e browser E2E real pendentes; CI existente cobre 3.12/3.13,
  e o Chromium foi bloqueado no início pelo ambiente sem sockets. Não alegar verificação visual ou WCAG integral.

## Medições sintéticas (uma regra decimal, 10% de divergências introduzidas)

Com `python -m scripts.benchmark_workbench --format csv --rows 1000`
e as demais variações, em Python 3.12.16, processo novo por caso. Inclui preparação, comparação
com validação no pai, e exportação. Os resultados reconhecem integralmente
os estados esperados para este corpus.

| Formato | Registros por fonte | Matched/divergent | Preparação s | Comparação s | Exportação s | Pico RSS filho MiB | Pico RSS pai MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| CSV | 1000 | 900/100 | 0,518 | 0,787 | 0,641 | 57,8 | 96,5 |
| XLSX | 1000 | 900/100 | 0,668 | 0,968 | 0,679 | 58,4 | 96,4 |
| CSV | 5000 | 4500/500 | 0,820 | 2,317 | 3,114 | 144,6 | 269,7 |

Manifestos: 1.145.238, 1.194.850 e 5.826.838 bytes respectivamente.
O RSS do filho é o máximo reportado pelo SO entre os filhos concluídos;
o do pai inclui preparação de fixtures, carregamento e exportação. Não são
limites rígidos nem resultados de uma série com distribuição estatística.
Versão do ambiente e dados diferentes podem mudar os tempos.
Não extrapolar para arquivos hostis, centenas de operadores ou melhoria
de tempo humano. Medir o caso real autorizado antes de decidir implantação.

## Teste adicional reproduzível no computador do operador

```bash
uv sync --locked --all-groups
uv run --locked --all-groups python -m pytest -q --cov=confere --cov-branch --cov-fail-under=80
uv audit --locked
uv run --locked --all-groups python -m scripts.benchmark_workbench --format csv --rows 5000
# Se já houver Node e Playwright com Chromium, indicar o módulo local:
uv run --locked node scripts/smoke_workbench.mjs /caminho/playwright/index.mjs
```

Sem Playwright, iniciar o CLI workbench com o exemplo do Dia 5 e verificar
manualmente em desktop/mobile: prévia, estado do botão antes/depois da
confirmação, teclado, recusa de entrada inválida, cancelamento, revisão,
exportação e reabertura. Testar leitor de tela e zoom antes de aceitar.
