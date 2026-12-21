# Pesquisa aplicada — Dia 1 (21/12/2026)

Complementa a [pesquisa anterior](PESQUISA.md). As referências foram conferidas
em páginas oficiais, publicações e repositórios. Não são validação de demanda.

## Evidência, decisão, teste

| Fonte | Implicação concreta | Verificação |
|---|---|---|
| Ma et al., [SpreadsheetBench, NeurIPS 2024](https://papers.nips.cc/paper_files/paper/2024/hash/ac840df270ac537dd74530a15c332684-Abstract-Datasets_and_Benchmarks_Track.html) | Layout variado e casos reais importam mais que uma planilha demonstrativa. | Corpus por família de layout; nenhum caso de produção presumido. |
| [SpreadsheetBench 2 Verified, 03/12/2026](https://spreadsheetbench.github.io/blog/spreadsheetbench-2-verified/) (relato técnico dos autores) | Revisão de 247 tarefas evidencia problemas em instruções, caches e gabaritos. | Gabaritos revisados independentemente, resultados versionados, nenhuma alegação de desempenho de IA a partir do benchmark. |
| Ragavan, Sarkar e Gordon, [Spreadsheet Comprehension, CHI 2021](https://www.microsoft.com/en-us/research/publication/spreadsheet-comprehension-guesswork-giving-up-and-going-back-to-the-author/) | Facilitar investigação, exibindo regra e localização. Amostra de 15 participantes, não generalizar à rotina administrativa. | Usuário deve localizar uma evidência em até dois cliques; avaliar no piloto. |
| Buneman, Khanna e Tan, [Why and Where, ICDT 2001](https://doi.org/10.1007/3-540-44503-6_20); [W3C PROV-DM](https://www.w3.org/TR/prov-dm/) | Entidades, atividades e derivação: fonte identificada por conteúdo, regra versionada, execução e evidência. | Contratos referenciam fonte/linha/célula; revisão é evento independente. Inspirado em PROV, sem afirmar conformidade RDF/PROV. |
| [Frictionless Table Schema](https://specs.frictionlessdata.io/table-schema/) | Tipo, ausência e chave primária são conceitos diferentes. | Valores ausentes separados de zero; chave composta configurável; chave textual não é número. Não declarar compatibilidade integral com a especificação. |
| Fellegi e Sunter, [A Theory for Record Linkage, JASA 1969](https://doi.org/10.1080/01621459.1969.10501049) | Evidência insuficiente é uma resposta válida. | Não parear duplicidades automaticamente. |
| Strojny e Beręsewicz, [BlockingPy, SoftwareX 2026](https://doi.org/10.1016/j.softx.2026.102583); [código](https://github.com/ncn-foreigners/BlockingPy) | Vizinhos aproximados podem reduzir pares candidatos quando não existem chaves comuns. | Adiar para experimento posterior com exemplos rotulados; não confundir vizinhança com igualdade. |
| Kleppmann e Riccomini, [Designing Data-Intensive Applications, 2ª ed. (2026)](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781098119058/) | Escolher simplicidade operacional e separar dados de origem e derivados. | Monólito modular; contratos e versões; sem microserviços no MVP. |
| [OWASP ASVS 5.0 (2025)](https://asvs.owasp.org/), [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) | Piloto privado não equivale a acesso irrestrito: autorização por recurso, negação por padrão. | Testes de acesso cruzado e rotas privadas antes de dados reais. |

## Alternativas e ferramentas

- [OpenRefine](https://github.com/OpenRefine/OpenRefine): filtros e revisão humana
  de agrupamentos; referência de fluxo, não dependência.
- [DataComPy](https://github.com/capitalone/datacompy): comparações tabulares, úteis
  como baseline em entradas com chave única; não usar pareamento posicional de
  duplicados como regra do produto.
- [Frictionless Python](https://github.com/frictionlessdata/frictionless-py):
  referência de relatórios de validação; não adicionar uma segunda camada genérica
  antes de conhecer os formatos do piloto.
- [Splink](https://github.com/moj-analytical-services/splink), [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz)
  e BlockingPy: opções de investigação para candidatos futuros; a primeira semana
  privilegia chaves exatas, revisão e explicação.
- [Pydantic](https://docs.pydantic.dev/latest/concepts/models/):
  validação tipada e geração de esquema; contratos congelados, tuplas e rejeição
  de chaves adicionais. A biblioteca não garante correção das regras do negócio.
- [Python csv](https://docs.python.org/3.12/library/csv.html):
  linha lógica e linha física podem divergir; preservar ambas.
- [openpyxl](https://openpyxl.readthedocs.io/en/stable/tutorial.html):
  cache de fórmula não equivale a recálculo. Na v1, toda fórmula em campo
  necessário será pendência, mesmo quando houver cache.
- [XlsxWriter](https://xlsxwriter.readthedocs.io/workbook.html):
  desativar detecção automática de fórmulas e URLs, gravar strings explicitamente.
- [Hypothesis](https://hypothesis.readthedocs.io/en/latest/):
  invariantes geradas de valores decimais; ampliar para ordem, cardinalidade e
  preservação no Dia 3.
- [uv](https://docs.astral.sh/uv/concepts/projects/layout/): lockfile exato, CI
  com --locked; versões de ações fixadas por SHA conforme
  [GitHub Secure Use](https://docs.github.com/en/actions/reference/security/secure-use).
- [Starlette TestClient](https://starlette.dev/testclient/): versão atual recomenda
  httpx2; o ambiente bloqueado no lockfile e a execução local foram verificados.

## Experimentos posteriores

1. Comparar tarefas equivalentes com Excel/Power Query e Confere; medir preparo,
   execução, revisão e correção, e não só o tempo de CPU.
2. Se chaves exatas não bastarem, comparar regras, RapidFuzz, Splink e BlockingPy
   usando recall dos candidatos, falsos vínculos e custo humano; nenhum aceite
   automático sem conjunto de avaliação específico.
3. Avaliar versões do formato de manifesto e rastreabilidade antes de adicionar
   banco analítico ou integração OpenLineage. SQLite é hipótese de armazenamento
   para instância pequena, sem pressupor escalabilidade horizontal.
4. IA de sugestão de colunas só se a comparação contra heurísticas comprovar
   economia de tempo sem aumento de erro crítico.


A [auditoria adicional do Dia 1](REVISAO_DIA_1.md) acrescenta fontes,
regressões reproduzidas e decisões que refinam este documento.
