# Arquitetura da v1 — decisão inicial

## Limites e fronteiras

```mermaid
flowchart LR
  U[Usuário convidado] --> G[HTTPS e identidade]
  G --> W[Aplicação web]
  W --> S[Serviços e autorização]
  S --> P[Ingestão e validação]
  P --> E[Motor determinístico]
  E --> R[Revisão e exportação]
  S --> D[(Metadados privados)]
  S --> T[Área temporária por execução]
```

O servidor do Dia 3 continua com apenas estado básico; ingestão e comparação
existem como módulos locais independentes de HTTP. A arquitetura acima é o alvo,
não uma topologia já implantada. O núcleo não depende de HTTP, sessão ou banco.

- **Domínio:** contratos v1, tuplas imutáveis e objetos congelados, sem operações livres.
- **Ingestão:** arquivo imutável identificado por hash, seleção de região confirmada,
  valores brutos, estados, referências e validação de formato. Implementado em
  `confere/ingest`: snapshot, leitor CSV, leitor OOXML restrito, normalização
  e pipeline. Nenhuma comparação nesta camada.
- **Motor:** índices por tuplas de chave, cardinalidade 1:1 e comparações tipadas.
  Implementado em `confere/engine.py`; gera resultado para cada grupo de chave
  ou registro inválido sem chave.
- **Serviços:** execução, autorização, limites, estado, perfil e revisão.
- **Persistência:** SQLite em volume persistente, um processo de escrita coordenado,
  índices por proprietário e execução e transações explícitas. Se concorrência
  ou exigências de hospedagem pedirem, migrar para PostgreSQL após medição.
- **Interface:** FastAPI, HTML/CSS, Jinja2 e HTMX nos próximos dias, sem scripts
  de terceiros e sem enviar dados a serviços de analytics.
- **Segurança:** login só por convite e autorização vinculada à identidade; o
  [plano de segurança](SEGURANCA.md) é bloqueador para upload remoto.

## Contratos e semânticas

- Fonte usa ID interno por origem (A/B), nome de exibição e SHA-256.
- RawCell diferencia tipo de origem e formato de apresentação; CellValue separa
  origem, normalização e estado. O texto decodificado não equivale aos bytes originais.
- JSON externo passa por jsonio: validação estrita, limites e chaves únicas.
- Layout e mapeamento têm índices de coluna base 1 e cabeçalhos esperados.
  Mudança de cabeçalho exige confirmação/remapeamento. Não identificar por nome somente.
- CSV: número de registro lógico inclui cabeçalho; referência contém também linhas
  físicas inicial e final. XLSX: aba e linha, sem semântica CSV.
- Chaves são tuplas ordenadas de strings, nunca concatenadas. Sem chave, o registro
  fica inválido isoladamente. Não remover zeros iniciais ou espaços sem regra
  explícita; nunca inventar zeros perdidos. Campos vazios não são zero.
- Comparação numérica aceita decimal finito, sem float e sem expoente na entrada
  contratual, com escala máxima de 8 casas. Motor usa contexto decimal local
  de precisão 40, recusa arredondamento/inexatidão e canoniza o sinal de zero.
  Localidade e formato de datas explícitos em A, com opção diferente para B.
  Limite de 16 dígitos inteiros e 8 decimais; diferença B−A admite 17
  inteiros. Datas canônicas ISO; tolerância inclusiva.
- Uma divergência não é diagnóstico da causa nem autorização de alteração financeira.
- Estados agregados: matched, divergent, only_left, only_right, duplicate, invalid.
  Precedência: chave inválida isolada; chave repetida pendente, mesmo sem par;
  demais chaves únicas; campos inválidos têm precedência sobre divergência.
  Resultado lógico original não muda quando uma pessoa revisa.
- Evidência exige todos os registros envolvidos e colunas de chave. FieldCheck
  exige referências das células comparadas. Manifesto valida pertença/região,
  consistência de regras, cobertura de contagem e unicidade de registros.
  O manifesto também recalcula a diferença declarada e verifica a tolerância
  contra os valores canônicos. Ainda é necessário verificar os valores contra
  os arquivos e gabaritos no motor.
- A contagem de controle utiliza linhas de entrada independentes da saída;
  um grupo pode incluir várias linhas. Totais monetários/quantitativos de pares
  válidos excluem pendências, sem representar o total completo da origem.
- Revisão representa ação humana separada; o vínculo a uma execução/resultado
  e a identidade do autor será garantido na camada de serviço.

## Fronteira de ingestão implementada

`inspect_path` verifica estrutura e devolve metadados e prévia limitada.
`open_pair` abre snapshots, examina as duas fontes, valida perfil/regiões e
oferece `PreparedRegion.rows()` de passagem única ao consumidor. Cada `PreparedRow` guarda
`RecordRef`, células brutas de toda região, tupla de chave canônica (ou None)
e campos normalizados identificados por regra. O consumidor precisa terminar
ambas as iterações e sair com sucesso do contexto, inclusive verificação final
dos originais, antes de persistir ou divulgar qualquer resultado.
`prepare_pair` é apenas uma sumarização desse fluxo, não um manifesto.

O parser XLSX não é um renderizador: o campo opcional `stored_value` mantém
o lexema XML aplicável (por exemplo, serial de data ou número armazenado);
`text` representa a interpretação bruta decodificada, não o texto visual no Excel.
Não executa fórmulas; cache não aceito. Rejeita construções fora do subconjunto.
A política mantém a origem e a normalização separadas e privilegia recusa
explícita sobre aceitação ambígua. A revisão limita o custo lógico de strings
compartilhadas e mapeamentos repetidos, recusa seleções ocultas e torna explícita
a política de unidade/formato numérico. Ver [revisão](REVISAO_DIA_2.md).

## Fronteira de comparação implementada (Dia 3)

```mermaid
flowchart LR
  P[Perfil confirmado] --> I[open_pair: snapshots e regiões]
  A[CSV/XLSX A] --> I
  B[CSV/XLSX B] --> I
  I --> C[Projeção sem células brutas]
  C --> G[Índice de chave e cardinalidade]
  G --> T[Checks tipados e evidências]
  T --> M[JSON sob orçamento]
  M --> V[Hashes finais e validação Manifest v1]
  V --> S[Resumo local]
  V --> F[Arquivo opcional privado]
```

O índice armazena somente referência, chave, estados, motivos categóricos e
valores normalizados das regras. Cada região é consumida uma vez. Agrupamento
por hash tem tempo esperado O(N+M), mais ordenação das chaves O(K log K) e custo
dos campos/chars, serialização, validação e leitura. Sem produto cartesiano.
Ordenação: chaves lexicográficas, depois inválidos isolados por lado e linha.
O JSON é montado em orçamento incremental por resultado; o manifesto completo
é revalidado a partir dos mesmos bytes que poderão ser publicados. Não divulgar
antes da verificação dos originais e da validação integral. Limites rígidos do
motor: 20 mil registros somados, 100 mil valores mapeados e até 16 MiB de JSON.
A memória inclui objetos temporários e a árvore validada; tais tetos não
são garantia de RSS máximo ou de capacidade remota.

`Comparison.summary()` conta grupos, registros por lado e checks por regra.
Totais decimais opcionais usam todos os pares integralmente válidos, inclusive
divergentes, e excluem os inválidos. Não correspondem à soma integral das fontes.
`write_manifest` publica o JSON somente em nome novo de diretório privado
(Linux com hard links), sem alterar fontes.

## Revisão local e exportação (Dia 4)

```mermaid
flowchart LR
  M[Manifest v1 validado] --> S[Sessão loopback]
  S --> UI[HTML CSS JS]
  S --> F[Filtros e páginas]
  S --> R[Eventos de revisão]
  R --> DB[(SQLite privado opcional)]
  S --> X[XLSX: fotografia de manifesto e eventos]
```

`confere.review_app` recebe somente o manifesto escolhido no terminal e
cria uma sessão em 127.0.0.1. Os endpoints não recebem caminhos nem arquivos.
A interface usa HTML, CSS e JavaScript nativos, sem dependência de CDN.
Listas retornam páginas de 25 grupos; evidências são paginadas por lado e
histórico por resultado. No Dia 4 a árvore validada e a filtragem ainda ficam
em memória, sob os limites de Dia 3. `ReviewStore` usa SQLite local (memória
ou arquivo), transações BEGIN IMMEDIATE, associação pelo SHA-256 dos bytes
do manifesto e revisão esperada para detectar conflitos. Eventos não
sobrescrevem o estado original. Não há trilha à prova de adulteração nem
identidade de operador remoto; o proprietário local controla o arquivo.
`export_xlsx` produz sete abas com openpyxl write-only, strings explícitas,
decimais textuais e preflight de tamanho/controles XML. A exportação usa um
snapshot dos eventos e uma thread, sem mais de uma geração simultânea.
MVP de revisão local, não sistema multiusuário; fronteiras de rede permanecem
fechadas.

## Bancada e fronteira de execução (Dias 5–6)

```mermaid
flowchart LR
  CLI[Seleção local de 3 caminhos] --> AUTH[Sessão loopback protegida]
  AUTH --> P[Worker: prévia sem valores]
  P --> U[Confirmação do operador]
  U --> W[Worker: comparação e hashes]
  W --> V[Validação final no pai]
  V --> R[Revisão e exportação v1]
  R --> D[(Diretório privado por execução)]
```

Nenhum endpoint aceita paths ou upload. A transição para revisão só ocorre
depois de validar manifesto, hashes, perfil, contagens e associação ao ID.
Um flock por raiz, subprocesso limitado por etapa e armazenamento dedicado
por execução permitem cancelamento, descarte e retomada local. O processo
principal também consome memória e a exportação é em thread, portanto não
há isolamento multiusuário nem sandbox de segurança completo. Ver
[Dia 5](DIA_5.md) e [Dia 6](DIA_6.md).

## Planejamento de testes

Os gabaritos versionados são independentes da implementação do motor. Testes
do Dia 1 conferem contratos, estrutura e cálculos simples dos exemplos; não
testam ingestão ou comparação por si só. Testes do Dia 2 agora exercitam
a ingestão local e seus resultados canônicos em CSV/XLSX; a comparação integral
do Dia 3 confronta o motor com gabaritos e um oráculo independente. O corpus será ampliado
por famílias de layout, com um conjunto de validação não usado para ajuste
de sugestões. A implantação exige teste de ponta a ponta independente.
