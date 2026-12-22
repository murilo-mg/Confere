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

O servidor do Dia 2 continua com apenas estado básico; a ingestão existe
como módulo local independente de HTTP. A arquitetura acima é o alvo,
não uma topologia já implantada. O núcleo não depende de HTTP, sessão ou banco.

- **Domínio:** contratos v1, tuplas imutáveis e objetos congelados, sem operações livres.
- **Ingestão:** arquivo imutável identificado por hash, seleção de região confirmada,
  valores brutos, estados, referências e validação de formato. Implementado em
  `confere/ingest`: snapshot, leitor CSV, leitor OOXML restrito, normalização
  e pipeline. Nenhuma comparação nesta camada.
- **Motor:** índices por tuplas de chave, cardinalidade 1:1 e comparações tipadas.
  Gera resultado para cada grupo de chave ou registro inválido sem chave.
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
  contratual, com escala máxima de 8 casas. O motor deverá definir contexto
  de precisão suficiente e política de arredondamento (sem redução silenciosa).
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

## Planejamento de testes

Os gabaritos versionados são independentes da implementação do motor. Testes
do Dia 1 conferem contratos, estrutura e cálculos simples dos exemplos; não
testam ingestão ou comparação por si só. Testes do Dia 2 agora exercitam
a ingestão local e seus resultados canônicos em CSV/XLSX; a comparação integral
ainda aguarda o motor. O corpus será ampliado
por famílias de layout, com um conjunto de validação não usado para ajuste
de sugestões. A implantação exige teste de ponta a ponta independente.
