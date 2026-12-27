# Manual de desenvolvimento — estado atual

O Dia 3 permite inspecionar, preparar e comparar planilhas localmente. O
resultado é um resumo e, opcionalmente, um manifesto JSON verificável.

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

## Conferência local (Dia 3)

```bash
install -d -m 700 data
uv run --locked python -m confere compare examples/pedidos_notas/profile.json \
  --left examples/pedidos_notas/pedidos.csv --right examples/pedidos_notas/notas.csv
uv run --locked python -m confere compare examples/pedidos_notas/profile.json \
  --left examples/pedidos_notas/pedidos.csv --right examples/pedidos_notas/notas.csv \
  --manifest data/pedidos.manifest.json --show-totals
uv run --locked python -m confere validate manifest data/pedidos.manifest.json
```

Para XLSX, gere os exemplos conforme a seção anterior e use o perfil
`data/examples/estoque_profile.json` com `estoque_contagem.xlsx` e
`estoque_sistema.xlsx` da mesma pasta. Formatos mistos requerem layout confirmado
para cada lado. Um manifesto existente, mesmo symlink, nunca é sobrescrito;
escolha um nome novo. O comando install acima cria/ajusta data para modo 0700;
use outro diretório privado se data precisar ser compartilhado. Somente diretórios existentes, pertencentes ao operador e
sem escrita de terceiros são aceitos na publicação Linux/hard link. Não use
diretórios compartilhados; preserve as fontes e manifeste apenas dados autorizados.

| Estado do grupo | Interpretação |
|---|---|
| matched | par único, todas as regras satisfeitas |
| divergent | par único válido, alguma regra fora da tolerância |
| only_left / only_right | chave única sem par |
| duplicate | chave repetida em pelo menos uma fonte; sem pareamento |
| invalid | chave pendente isolada, ou par único com algum campo pendente |

As contagens de grupos e de registros por fonte são distintas. No exemplo de
pedidos/notas: 7 grupos, 6 registros A e 7 B, 2 grupos matched, 1 divergent,
1 only_left, 1 only_right, 1 duplicate, 1 invalid. O total opcional da regra
valor em 3 pares integralmente válidos é A=1450,00, B=1475,00, B−A=25,00.
Não representa os totais de todos os pedidos/notas. A saída padrão não contém
chaves, nomes de arquivos ou valores de células. IDs de regras e contagens
ainda podem ser metadados sensíveis. `--show-totals` revela somas por regra,
`--manifest` revela chaves, valores canônicos, nomes e referências; guarde localmente.
Código 0 indica que a conferência foi executada com sucesso, não que todas as
linhas estejam corretas. 1 indica falha, sem resumo ou manifesto parcial em erros
normais de leitura/validação/limite. Um erro excepcional de I/O após publicação
pode deixar um arquivo completo; verifique o destino antes de repetir.

Tetos locais de `compare`: 20 mil registros somados, 100 mil valores mapeados
e 16 MiB de JSON. Um perfil largo pode exceder o orçamento com menos linhas.
Não aumente limites sem medir; aguarde estratégia paginada/persistente para
conferências maiores. Ensaio:
```bash
uv run --locked --all-groups python -m scripts.benchmark_compare --format csv --rows 10000
uv run --locked --all-groups python -m scripts.benchmark_compare --format xlsx --rows 10000
uv run --locked --all-groups python -m scripts.benchmark_compare --format csv --rows 10000 --scenario duplicate
```

## Interface de revisão e exportação (Dia 4)

```bash
uv run --locked python -m confere review --demo
```

Use apenas o link impresso no terminal, com o token após #token=. O navegador
remove o fragmento e mantém o token na sessão da aba. A demo usa o exemplo
sintético de pedidos/notas do Dia 3. Para abrir um manifesto já gerado e
persistir o histórico local:

```bash
install -d -m 700 data
uv run --locked python -m confere review --manifest data/pedidos.manifest.json --db data/reviews.sqlite
```

Use o nome do manifesto que realmente foi criado no Dia 3. O diretório do
banco deve pertencer ao operador, em modo 0700; o arquivo SQLite em 0600.
Sem --db o histórico é descartado ao encerrar. Com --db, a reabertura do mesmo
manifesto (bytes idênticos) recupera as decisões; arquivo diferente não
herda decisões automaticamente. Ações Ciente, Investigar, Resolvido
externamente são anotações, não aprovações nem correções de dados. Uma
nova decisão cria evento separado. Conflito entre duas abas pede reabertura.
O progresso conta grupos não correspondentes que têm alguma decisão, não
grupos resolvidos. Um registro de investigação permanece pendente.

O botão Exportar XLSX baixa uma fotografia do manifesto completo e das
decisões existentes quando a exportação inicia, mesmo se a tabela estiver
filtrada. Abas: Execução, Chaves, Regras, Grupos, Verificações, Evidências,
Revisões. Decimais são texto canônico exato e não células calculáveis.
Campos incompatíveis com XML/XLSX são recusados, nunca truncados. O JSON
original continua sendo a fonte da verdade. O download é sensível; não
versionar nem compartilhar sem autorização.

A sessão é **local**, não abra porta, túnel, proxy ou bind externo. O processo
não aceita documentos por HTTP. Encerre com Ctrl+C. Para visualizar o layout
sintético sem servidor, use a prévia HTML entregue ou reproduza:

```bash
uv run --locked --all-groups python -m scripts.preview_review --out data/previa.html
```

A prévia permite filtros e decisões simuladas, sem persistência ou exportação
real. Não use para documentos reais.

## Manutenção

Atualize README/CHANGELOG/arquitetura/segurança e o documento do dia na mesma
mudança que modificar comportamento. Mantenha decisões anteriores identificadas
como históricas, testes e gabaritos independentes atualizados.
Não versionar documentos reais, credenciais, bancos, arquivos temporários ou
exportações. A documentação é mantida junto ao código, não por sincronização
automática de texto; revisão e CI são parte do fluxo de cada mudança.
