# Manual de desenvolvimento — estado atual

O Dia 2 permite inspecionar e preparar planilhas localmente. Ainda não produz
um resultado de conciliação.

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

## Inspeção e preparação locais

CSV: confirme o encoding e separador. Para BOM use `utf-8-sig`; outras opções
são `utf-8`, `cp1252` e `semicolon`, `comma`, `tab`.

```bash
uv run --locked python -m confere inspect examples/pedidos_notas/pedidos.csv --encoding utf-8 --delimiter semicolon --show-values
uv run --locked python -m confere prepare examples/pedidos_notas/profile.json --left examples/pedidos_notas/pedidos.csv --right examples/pedidos_notas/notas.csv
```

XLSX: gere o corpus e os perfis adaptados com cabeçalho na linha 3 e início na 4.

```bash
uv run --locked --all-groups python scripts/generate_xlsx_examples.py
uv run --locked python -m confere inspect data/examples/pedidos_notas_pedidos.xlsx
uv run --locked python -m confere inspect data/examples/pedidos_notas_pedidos.xlsx --sheet Dados --show-values
uv run --locked python -m confere prepare data/examples/pedidos_notas_profile.json --left data/examples/pedidos_notas_pedidos.xlsx --right data/examples/pedidos_notas_notas.xlsx
```

Sem `--sheet`, XLSX lista abas sem prévia. `--preview 0` desativa amostras;
o padrão é 5 linhas, máximo 20; na inspeção, até 12 colunas, e no XLSX as
linhas esparsas podem saltar números. `--show-values` revela até 120 caracteres
por valor na prévia: evite compartilhar essa saída. Mesmo sem a flag a saída
possui nomes de arquivo/aba, hashes, coordenadas e metadados. Não é anonimização.

O resumo contém `input_rows`, `rows_with_valid_key`, `rows_ready`,
`rows_pending` e contagens de estados das células mapeadas.
Pendências não causam, por si só, exit code 1: a preparação pode ser concluída
com células inválidas ou fórmulas. Erro estrutural, arquivo incompatível,
limite excedido ou alteração detectada no original interrompe a execução com
código 1 e diagnóstico. Corrija o perfil ou solicite tabela simples autorizada;
não aumente limites indiscriminadamente. O arquivo original não é regravado.
Não conclua que as fontes coincidem a partir desse resumo.

Variáveis opcionais estão em `.env.example`; são lidas do ambiente do processo,
não automaticamente de um arquivo .env. Veja `confere/config.py` para padrões.

Ensaio de desempenho (Linux):

```bash
uv run --locked --all-groups python -m scripts.benchmark_ingest --format csv --rows 10000
uv run --locked --all-groups python -m scripts.benchmark_ingest --format xlsx --rows 10000
```

## Tratamento de pendências e compatibilidade (revisão)

- Para uma região com linhas/colunas ocultas, desfaça a ocultação em uma
  cópia autorizada e confirme o intervalo. Filtros ativos bloqueiam a aba;
  um botão de filtro sem critério não é bloqueado. A inspeção indica
  `hidden_rows`, `hidden_column_ranges`, `active_filter` e `default_hidden`.
- Números em formatos de moeda, percentual, escala ou unidades personalizadas
  ficam pendentes. Confirme a unidade real da coluna com o responsável e
  exporte uma tabela simplificada em unidade única e formato numérico simples.
  O Confere não converte moeda/unidade nem arredonda pela aparência.
- Chave com controles invisíveis ou quebra de linha fica pendente. O bruto
  permanece rastreável; não são removidos caracteres silenciosamente.
- A preparação tem limites sobre células, caracteres decodificados, quantidade
  e caracteres de valores mapeados. Arquivos grandes ou regras repetidas
  podem excedê-los; não elevar limites indiscriminadamente.
- Para conferir interoperabilidade local com uma instalação de LibreOffice,
  rode `uv run --locked --all-groups python -m scripts.check_libreoffice`.
  Veja [revisão do Dia 2](REVISAO_DIA_2.md) para os limites do ensaio.

## Manutenção

Atualize README/CHANGELOG/arquitetura/segurança e o documento do dia na mesma
mudança que modificar comportamento. Mantenha decisões anteriores identificadas
como históricas, testes e gabaritos independentes atualizados.
Não versionar documentos reais, credenciais, bancos, arquivos temporários ou
exportações. A documentação é mantida junto ao código, não por sincronização
automática de texto; revisão e CI são parte do fluxo de cada mudança.
