# Dia 1 — auditoria adicional antes do push

21/12/2026 · revisão da fundação 0.1.0, ainda sem implantação.

## Achados reproduzidos e correções

| Achado no código inicial | Risco | Correção entregue |
|---|---|---|
| Decimais com zeros à direita e centenas de casas passavam | Perda de limite e serialização gigante; aritmética ambígua | Limites lexicais e de expoente, 16 inteiros + 8 decimais, sem arredondamento; diferença admite 17 inteiros |
| model_copy(update=...) ignora validação por padrão; Literal[1] aceitava true | Perfis/versões inválidos atravessavam a fronteira | Revalidação de instâncias (inclusive aninhadas) e versão inteira estrita |
| JSON com a mesma propriedade duas vezes | Interpretação silenciosa do último valor | Leitura UTF-8 estrita, rejeição de duplicatas aninhadas e constantes não finitas; tamanho máximo local |
| Coordenada Excel impossível e linha física CSV inconsistente | Evidências não verificáveis | Limites físicos, aba válida, linhas físicas sem sobreposição |
| Manifesto podia declarar diferença e estado incompatíveis com os valores | Falso resultado de conferência | Conferir diferença B−A, data ISO, tolerância inclusiva e estado por regra; não prova correspondência com os arquivos |
| Contagem podia esconder lacuna na região explícita, evidência duplicada ou par inválido sem verificação | Registro perdido/ambíguo | Cobertura integral da região selecionada, evidência única e invariantes do par |
| Valor bruto sem tipo; perfil pressupunha o mesmo formato regional em A e B | Identificador tratado como número; data ambígua | RawCell tipada, formato numérico separado, estados explícitos e formato opcional para B |
| Superfície HTTP de desenvolvimento e ausência de medição de cobertura | Endpoints desnecessários, regressões invisíveis | OpenAPI desativado, cabeçalhos fixos; testes de branches e piso inicial 80%, auditoria de dependências em CI |

**Limites deliberados.** A API interna Pydantic não é uma fronteira de entrada não
confiável: usar `confere.domain.jsonio.read_contract` / `validate_json` para JSON
externo, não `model_validate_json` diretamente. O primeiro passe JSON detecta
duplicatas e o segundo valida tipos; é uma troca por clareza, não um parser
streaming. Teto de 256 KiB por perfil e 64 MiB por manifesto local, não limites
de upload. O contrato não verifica hash contra arquivos, identidade do autor,
ou se os valores normalizados têm origem verdadeira. Não usar model_construct
nem model_copy(update=...) como validação. O limite de 32.767 caracteres por
célula é conservador para futura exportação XLSX. Números Excel têm limitações
próprias, portanto o domínio não promete recuperar dígitos já perdidos.

A nova estrutura CellValue/RawCell é uma mudança pré-lançamento (ainda não há
consumidores implantados). Os dois perfis sintéticos existentes continuam
válidos; campos opcionais de B herdam A quando ausentes. Sem migração de dados.
Nenhuma autorização de upload, identidade, processamento remoto ou implantação
foi adicionada.

## Evidência de execução local

- 77 testes em Python 3.12.16 e 3.13.5; cobertura combinada de linhas e branches 85,24% em ambos (piso 80%).
- Ruff (análise e formatação), lockfile e validação dos dois perfis.
- Auditoria uv: 32 pacotes avaliados sem vulnerabilidades conhecidas ou estados
  adversos retornados na consulta; comando experimental, resultado pontual,
  não atestado de segurança.
- Ensaio sintético não representativo de produção: manifesto JSON de 5.000
  registros somente-A, 1.437.269 bytes, validado em aproximadamente 0,13 s no
  ambiente local, em uma execução. Não mede XLSX/CSV, rede, concorrência,
  memória máxima ou comparação; não usar como SLA.
- Faltam testes de ponta a ponta, corpus real anonimizado, benchmark de
  ingestão e controles de piloto. Cobertura não é sinônimo de corretude.
  CI remota só é confirmada depois do push.

## Pesquisa adicional e relação com decisões

**Pesquisa acadêmica (artigos revisados por pares):**

- Poon et al. (2024), [Spreadsheet quality assurance: a literature review](https://doi.org/10.1007/s11704-023-2384-6),
  Frontiers of Computer Science, 18, 182203. Sustenta distinguir prevenção,
  detecção e revisão de erros; motivação para corpus, evidência e testes, não
  prova da precisão do Confere.
- Van den Burg, Nazabal e Sutton (2019), [Wrangling Messy CSV Files by Detecting
  Row and Type Patterns](https://doi.org/10.1007/s10618-019-00646-y), Data Mining
  and Knowledge Discovery 33, 1799–1820, Alan Turing Institute/Edinburgh.
  [Artefato reprodutível](https://zenodo.org/records/3354486) e
  [CleverCSV](https://github.com/alan-turing-institute/CleverCSV). A diversidade de
  dialetos justifica sugestões conservadoras e confirmação; resultado daquele
  corpus não equivale à acurácia em arquivos administrativos brasileiros.
- Ma et al. (2024), [SpreadsheetBench](https://mlanthology.org/neurips/2024/ma2024neurips-spreadsheetbench/),
  NeurIPS Datasets and Benchmarks, DOI 10.52202/079017-3007. Exemplos oriundos de
  cenários de fóruns incluem tabelas não padronizadas. Inspira testes com
  cabeçalhos deslocados, múltiplas tabelas e regiões escolhidas explicitamente;
  não implica necessidade de LLM no piloto.

**Documentação técnica, repositórios e discussões:**

- [Pydantic Discussion #8960](https://github.com/pydantic/pydantic/discussions/8960):
  model_copy não revalida o update; revalidate_instances aplicado e testado.
- [RFC 8259 §4](https://datatracker.ietf.org/doc/html/rfc8259#section-4) e
  [Python JSON](https://docs.python.org/3.12/library/json.html): chaves repetidas
  não possuem interoperabilidade previsível; rejeitar no limite de entrada.
- [Python Decimal](https://docs.python.org/3.12/library/decimal.html):
  contexto dedicado para diferença B−A, sem depender do contexto global.
- [Excel — especificações e limites](https://support.microsoft.com/en-us/excel/excel-specifications-and-limits):
  limites físicos e precisão; identificadores longos devem ser texto.
- [openpyxl — leitura otimizada](https://openpyxl.readthedocs.io/en/latest/optimized.html),
  [datas/horas](https://openpyxl.readthedocs.io/en/stable/datetime.html),
  [segurança XML](https://openpyxl.readthedocs.io/en/stable/index.html):
  dimensões declaradas não confiáveis, sistemas de datas e necessidade de
  defusedxml; aplicar no Dia 2, não presumir proteção do modo read_only.
- Stack Overflow, [formato com zeros à esquerda](https://stackoverflow.com/questions/73392353/openpyxl-retrieving-special-formatting-information-from-cell)
  e [cache de fórmulas](https://stackoverflow.com/questions/36116162/python-openpyxl-data-only-true-returning-none):
  relatos motivam testes locais; não são especificações normativas.
- [Python CSV](https://docs.python.org/3.12/library/csv.html): reader.line_num,
  newline vazio e dialeto estrito. [python-calamine](https://github.com/dimastbk/python-calamine):
  opção de desempenho; comportamento padrão omite área vazia inicial, logo
  exige cuidado com coordenadas. Não migrar sem ensaio de fidelidade.
- [uv audit](https://docs.astral.sh/uv/reference/cli/#uv-audit),
  [pip-audit](https://github.com/pypa/pip-audit): auditorias do lockfile, escolha
  por uv para não manter segunda ferramenta; verificar alertas e falhas de rede.

Próximo recorte e critérios: [DIA_2.md](DIA_2.md).
