# Revisão técnica, evidências e medições — Dia 3

## Decisões e regressões

| Problema | Controle e verificação |
|---|---|
| Duplicatas 1:n, n:1, n:m ou sem par | Grupo não multiplicado, evidência de todos os registros; testes parametrizados e corpus com 20 mil registros em uma chave. |
| Chaves ausentes, controles invisíveis, colisões de normalização | Registros inválidos isolados; tupla de componentes sem concatenação; testes de colisão e chave parcial. |
| Precisão, tolerância, datas e fórmulas | Diferença B−A exata, tolerância inclusiva, limite decimal de 17 inteiros no delta; ano bissexto, data pendente, fórmula XLSX com cache, contexto ambiental de baixa precisão. |
| Uma regra pendente e outra divergente | Avaliar todas, preservar diferença válida e estado agregado inválido; não misturar totais de pares pendentes. |
| Manifesto incompleto, valores pendentes incoerentes | Revalidar bytes publicados, controlar contagens independentes, lacunas e unicidade; FieldCheck inválido só admite zero ou um valor canônico presente. Testes de adulteração e regressão de contratos. |
| Memória e JSON | Projeções sem células brutas, limites prévios de linhas/mapeamentos, orçamento de bytes UTF-8 por resultado; rejeição acima do teto. |
| Originais alterados e falha de saída | Mutação induzida antes da verificação final, destino já existente, link simbólico, pasta compartilhada e erro de fsync; sem sucesso parcial em erros normais. |
| Vazamento | Resumo sem chaves/valores, totais opt-in, manifesto sem sobrescrita e 0600; repr do objeto de comparação não inclui payload. |

## Verificações

- Suíte anterior: 204 testes, cobertura 86,85%.
- Cópia limpa com patch aplicado: 239 testes aprovados (35 a mais),
  cobertura de linhas/ramos 88,91%, motor 99%, saída 100%.
- Novos testes: gabaritos independentes de pedidos/notas e estoque, em CSV,
  XLSX e misto; oráculo de varredura de listas pequenas com 55 exemplos
  gerados por Hypothesis (além da suíte anterior), permutação e troca de lados.
- Lint e formato Ruff aprovados; lockfile verificado offline (34 pacotes
  resolvidos pelo uv, sem mudança de dependências nem do lockfile).
- Limitação do ambiente de verificação: o sandbox recusa send() entre sockets
  locais usados pelo asyncio para despertar o loop de TestClient. O teste
  HTTP antigo bloqueava no portal thread/asyncio. Foi verificado com um
  executor temporário que agenda wakeups a cada 10 ms; não houve alteração
  dos testes HTTP existentes nem do código do loop no projeto. A CI normal
  deverá rodar sem esta adaptação nas versões 3.12/3.13.
- Smoke do CLI em pasta com umask 0002 identificou que data/ pode nascer 0775.
  A escrita recusou corretamente; o manual e a CI agora preparam data/ 0700
  com install -d -m 700 antes de publicar.
- A auditoria `uv audit --locked` nesta execução não pôde consultar OSV
  por falha de DNS/rede. A CI do commit-base passou a auditoria e o lockfile
  permanece idêntico; isso não é uma auditoria nova. Reexecutar com rede antes
  de publicar, inclusive CI Python 3.13 (não disponível localmente).

## Benchmark sintético Linux

Python 3.12.3, execução local por processo, dados gerados em pasta temporária.
Tempo de ponta a ponta inclui ingestão, índice, resultados, serialização,
revalidação e resumo, mas exclui geração das fontes e gravação do destino.
RSS pico inclui geração e todo o processo. Dois ensaios por caso salvo
quando indicado; houve outras verificações concorrentes no ambiente, portanto
os números são indicativos, não benchmark isolado nem promessa de serviço.
Uso de uma chave textual curta e campos decimais; casos reais podem variar.

| Formato / caso | Linhas por fonte | Regras | Grupos | JSON bytes | Tempo mediano / máximo (s) | RSS máximo (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| CSV, pares únicos | 1.000 | 1 | 1.000 | 1.149.806 | 0,805 / 0,809 | 60,6 |
| CSV, pares únicos | 10.000 | 1 | 10.000 | 11.724.858 | 8,498 / 8,644 | 255,4 |
| XLSX, pares únicos | 1.000 | 1 | 1.000 | 1.199.418 | 1,443 / 1,467 | 61,1 |
| XLSX, pares únicos | 10.000 | 1 | 10.000 | 12.062.438 | 16,367 / 16,989 | 251,1 |
| CSV, todas duplicadas | 10.000 | 1 | 1 | 4.208.217 | 4,755 / 4,993 | 131,8 |
| CSV, todas exclusivas | 10.000 | 1 | 20.000 | 6.928.082 | 5,433 / 5,444 | 165,5 |
| CSV, pares largos | 1.000 | 8 | 1.000 | 5.511.051 | 4,697 / 4,889 | 138,2 |
| CSV, pares largos | 3.500 | 8 | recusado | — | 9,161 (1 ensaio) | 74,1 |
| CSV acima do teto de registros | 50.000 | 1 | recusado | — | 1,097 / 1,129 | 45,0 |

Na carga CSV de 10 mil pares, construção+serialização levou 5,435–5,777 s,
validação 2,822–2,875 s e resumo 0,042–0,045 s. A representação validada
consome memória significativa apesar de não manter as células brutas; não
é correto extrapolar desempenho linear até 50 mil pares. A carga com 20 mil
registros em uma chave gera um grupo, não 100 milhões de pares. O caso com
3.500 pares/8 regras é recusado pelo teto de manifesto, e o de 50 mil por
fonte pelo teto de registros. Não houve truncamento.

Reprodução: `python -m scripts.benchmark_compare --format csv --rows 10000`;
opções `--scenario duplicate|exclusive|paired`, `--rules` e `--format xlsx`.

## Pendências e porta de saída

A versão permanece 0.1.0 de desenvolvimento, sem nova dependência.
Compatibilidade XLSX restrita ao subconjunto do leitor. Não usar arquivos reais
sem autorização. Sem upload, autenticação, revisão interativa, persistência de
execuções ou piloto remoto. CI da atualização ainda depende de aplicação e
push pelo mantenedor; verificar auditoria com rede e GitHub Actions antes de
avançar para implantação.
