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

O servidor do Dia 1 tem apenas estado básico. A arquitetura acima é o alvo,
não uma topologia já implantada. O núcleo não depende de HTTP, sessão ou banco.

- **Domínio:** contratos v1, tuplas imutáveis e objetos congelados, sem operações livres.
- **Ingestão:** arquivo imutável identificado por hash, seleção de região confirmada,
  valores brutos, estados, referências e validação de formato. Nenhum cálculo nesta camada.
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

## Planejamento de testes

Os gabaritos versionados são independentes da implementação do motor. Testes
do Dia 1 conferem contratos, estrutura e cálculos simples dos exemplos; não
testam uma ingestão ou comparação ainda inexistente. O corpus será ampliado
por famílias de layout, com um conjunto de validação não usado para ajuste
de sugestões. A implantação exige teste de ponta a ponta independente.
