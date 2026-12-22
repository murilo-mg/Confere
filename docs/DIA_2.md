# Dia 2 — ingestão segura e normalização

Relatório da primeira entrega do Dia 2. A [revisão técnica](REVISAO_DIA_2.md)
registra os controles adicionais e resultados mais recentes e prevalece onde
houver diferença de comportamento.

Data: 22/12/2026. Base: Dia 1 publicado em `f5375dd`. Estado: implementado
localmente, não publicado. Este relatório substitui o planejamento preliminar,
que permanece no histórico Git.

## Entrega

1. Snapshot limitado, sem escrita na fonte, com SHA-256, tamanho e identidade
   do arquivo. O conteúdo é relido e verificado após a execução bem-sucedida.
2. CLI `inspect` lista extensão observada, abas, ocultação e mesclagens; prévia
   limitada e sem valores por padrão. Não adivinha o cabeçalho ou dialeto.
3. CLI `prepare` confirma regiões conforme perfil existente, verifica tipos e
   cabeçalhos por índice e aplica orçamento combinado das duas fontes.
4. Cada linha preparada preserva as células da região, coordenadas, chaves e
   estados das regras mapeadas; XLSX mantém também o valor numérico armazenado
   quando aplicável. CSV conserva linha física inicial/final e registro lógico.
5. Normalização textual, decimal e de datas por perfil. Fórmula, erro, ausência
   e tipo incompatível são tratados como pendências, não como zero ou valor válido.
6. Resumo de contagem, chaves válidas, linhas prontas/pendentes e prévia opcional.
   A interface `open_pair` entrega iteradores ao motor futuro: só publicar
   resultados após consumir ambos e sair do contexto com sucesso.

## Decisão de implementação

Em vez de `load_workbook(read_only=True)`, a leitura XLSX utiliza `zipfile`,
`defusedxml` e um leitor OOXML tabular restrito, com os helpers de formato do
openpyxl. A motivação é evitar depender dos limites declarados em dimension e
não transformar valores decimais em ponto flutuante. Consulte
[PESQUISA_DIA_2.md](PESQUISA_DIA_2.md) para fontes e alternativas.

- CSV: UTF-8, UTF-8-SIG ou CP1252; ponto e vírgula, vírgula ou tab; aspas duplas
  padrão. Gramática validada antes do leitor padrão. BOM exige UTF-8-SIG.
  Largura de cada registro selecionado deve corresponder à do cabeçalho
  (registros completamente vazios são contabilizados à parte, como pendência).
- XLSX: pacote OOXML transicional tabular com shared strings ou inline strings,
  números, booleanos, erros, datas e fórmulas simples. Coordenadas verificadas,
  dimensões declaradas não usadas; linhas ausentes dentro da região contabilizadas.
  Recusa relações externas, macros, partes desconhecidas e construções não
  suportadas (gráficos, tabelas estruturadas, fórmulas compartilhadas/matriciais,
  estilos implícitos não triviais de linha/coluna). Abas ocultas não selecionáveis;
  mesclagens que atingem o cabeçalho ou dados escolhidos são recusadas.
- Decimal: ponto/vírgula e agrupamento de milhares exclusivamente conforme
  locale confirmado. Não arredonda automaticamente, não remove moeda ou unidade,
  não interpreta porcentagem de Excel. Valores numéricos OOXML são lidos como
  texto decimal; não recupera precisão perdida pelo software produtor.
- Chaves: texto, trim/casefold apenas conforme perfil; número formatado como
  identificador fica pendente. Datas textuais estritas e datas nativas canônicas;
  horários, durações e datetime não viram datas truncadas.
- Limites: conforme [SEGURANCA.md](SEGURANCA.md); o conteúdo não é enviado
  a serviços externos, e a leitura XLSX não executa nem abre arquivos no Office.

## Validação e semântica

Os exemplos sintéticos de pedidos/notas e estoque têm origem independente e são
preparados em CSV e em XLSX com cabeçalho deslocado. Os testes verificam valores
canônicos, referências, contagens e preservação dos originais. Também cobrem
arquivos hostis/truncados, cabeçalhos alterados, tipos inesperados, precisão,
BOM/CP1252, dados esparsos, fórmulas/cache, erros, datas 1900/1904, estilos,
limites de expansão/elementos XML e mudanças do original.

`rows_ready` significa apenas que todos os campos e chaves mapeados daquela linha
foram normalizados. Não indica correspondência, unicidade, ausência de divergência
nem confiabilidade contábil. O gabarito de conciliação completa será avaliado pelo
motor no próximo dia.

O código está submetido aos testes automatizados e ao piso de 80% de cobertura
de linhas e ramos. A CI executará a matriz Python 3.12 e 3.13 após publicação;
resultados locais e medidas constam abaixo. A execução não altera documentos
originais: a comparação de hash é uma verificação local pontual, não proteção
contra qualquer processo concorrente.

| Verificação local | Resultado |
|---|---|
| Python 3.12.16 | 170 testes aprovados, cobertura de linhas/ramos 86,44% |
| Python 3.13.5 | 170 testes aprovados, cobertura de linhas/ramos 86,44% |
| Ruff lint e formatação | aprovados, 25 arquivos Python |
| uv lock --check | lockfile consistente |
| uv audit --locked | 33 pacotes auditados, sem vulnerabilidades conhecidas ou estados adversos na consulta |
| Smoke CLI | pedidos/notas CSV e estoque XLSX: aprovados |

O Dia 1 tinha 77 testes; o Dia 2 acrescenta 93 casos contados pelo pytest.
Os resultados não comprovam ausência de falhas ou compatibilidade geral.

## Desempenho

Ensaio reproduzível em Linux, com `scripts/benchmark_ingest.py`: duas fontes
sintéticas de três colunas, uma chave textual e um decimal mapeados, sem prévia.
O tempo mede preparação (não geração); RSS é o pico de todo o processo incluindo
geração. Uma execução por configuração, não estatística de latência de produção.

| Formato | Registros por fonte | Células selecionadas somadas | Bytes dos dois arquivos | Tempo (s) | RSS pico (MiB) |
|---|---:|---:|---:|---:|---:|
| CSV | 1000 | 6000 | 50059 | 0.063 | 34.4 |
| CSV | 10000 | 60000 | 500059 | 0.607 | 36.4 |
| CSV | 50000 | 300000 | 2500059 | 3.032 | 45.0 |
| XLSX | 1000 | 6000 | 37854 | 0.244 | 36.5 |
| XLSX | 10000 | 60000 | 279378 | 2.083 | 36.6 |
| XLSX | 50000 | 300000 | 1350091 | 10.771 | 38.4 |

## Fora do recorte

Não há motor de correspondência, exportação, persistência de execuções, upload,
autenticação, OCR, sugestão por IA ou interface gráfica de conferência.
Leitura XLSX tem suporte deliberadamente restrito, não valida toda a especificação
OOXML, não reproduz formatação na tela nem promete compatibilidade com todos os
arquivos de Excel/LibreOffice. Arquivos válidos complexos podem precisar ser
exportados pelo operador como tabela simplificada. Usar dados reais somente
após autorização, revisão do corpus e portas de segurança do piloto.

Próximo: [DIA_3.md](DIA_3.md).
