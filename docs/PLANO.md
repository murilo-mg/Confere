# Plano do Confere

Versão 0.1 do plano — 17 de dezembro de 2026. Base de pesquisa em [PESQUISA.md](PESQUISA.md); hipóteses a validar em [DECISOES.md](DECISOES.md).

## 1. Objetivo e hipótese

**Objetivo:** reduzir o tempo e os erros de uma conferência administrativa recorrente entre arquivos, mantendo cada resultado verificável por uma pessoa.

**Hipótese de valor:** uma rotina administrativa específica pode envolver trabalho manual repetido para interpretar formatos, comparar registros e investigar exceções. Um fluxo que exibe as regras e as fontes pode reduzir esse trabalho. Isso ainda é hipótese: pesquisa geral não identifica a rotina do irmão nem demonstra vantagem sobre as ferramentas já disponíveis.

**Pessoa inicial:** profissional administrativo que recebe planilhas de áreas ou fornecedores diferentes, compara registros e entrega um relatório ou uma planilha consolidada. O irmão do criador será o primeiro contato de descoberta, sujeito à permissão dele e às regras da empresa para uso de dados.

**Resultado esperado para o usuário:** “Enviei os arquivos de dois períodos/fontes, entendi as regras aplicadas, revisei o que estava incerto e recebi uma lista de diferenças que consigo explicar com as células de origem.”

## 2. Primeiro caso de uso

Hipótese de descoberta: observar três execuções de tarefas recorrentes e escolher a que combine frequência, custo de erro e repetibilidade. Conferir pedidos contra notas, pagamentos ou entregas é apenas um exemplo; não será assumido como tarefa do usuário.

Exemplo fictício: `pedidos_dezembro.xlsx` contém número, fornecedor, data e valor previsto; `notas_recebidas.csv` contém número da nota, referência do pedido, fornecedor, data e valor cobrado. O Confere deve encontrar pedidos sem nota, notas sem pedido, duplicidades e diferenças de valor. Para cada item, registra a regra e a origem das informações.

**Não automatizar uma decisão contábil:** o sistema aponta fatos e cálculos; a pessoa decide o que ajustar, cobrar ou aprovar.

### Critérios de sucesso do piloto

- A pessoa conclui a conferência de ponta a ponta com os próprios arquivos e sem ajuda do desenvolvedor na segunda execução.
- Consegue identificar a origem de qualquer valor do relatório em até dois cliques na interface ou pelas colunas de proveniência do arquivo exportado.
- Nenhuma correspondência ambígua é aceita sem revisão. Nenhum valor sem base confiável entra em soma como se fosse zero.
- Medimos tempo total incluindo preparação, revisão e correções, comparado ao processo atual. Não fixar uma meta percentual antes da linha de base; reportar diferenças por tarefa e incerteza quando houver amostra suficiente.
- O usuário declara que usaria a ferramenta na próxima ocorrência da tarefa e consegue apontar ao menos um ganho concreto.

## 3. Fluxo de produto

```mermaid
flowchart LR
  A[Importar arquivos] --> B[Inspecionar abas e regiões]
  B --> C[Mapear colunas e tipos]
  C --> D[Revisar regras propostas]
  D --> E[Executar comparação]
  E --> F[Revisar pendências]
  F --> G[Exportar resultado e trilha]
  G --> H[Salvar procedimento para próximo período]
```

1. **Importar:** carregar os arquivos necessários à tarefa observada. Mostrar nome, tamanho, abas, linhas estimadas, possíveis fórmulas e erros de leitura. O original permanece intacto.
2. **Selecionar dados:** mostrar prévia de cada aba e sugerir o cabeçalho e o intervalo de dados. A pessoa pode corrigir. Não esconder abas ou regiões descartadas.
3. **Mapear campos:** indicar qual coluna representa identificador, data, valor e outras chaves. Mostrar exemplos e tipo lido; impedir que um CNPJ com zero inicial vire número.
4. **Definir comparação:** propor chaves, tolerância e tratamento de repetidos em linguagem simples. Mostrar uma versão estruturada da regra e exemplos de pares que ela encontraria.
5. **Executar:** gerar contagens e totais para cada classe: correspondência exata, diferença, somente na origem A, somente na origem B, duplicado, ambíguo e inválido.
6. **Revisar:** ordenar pendências por impacto e permitir abrir lado a lado linhas e células de origem. Aceitar, recusar ou marcar “investigar depois”, registrando quem decidiu e quando em uso multiusuário futuro.
7. **Exportar:** novo `.xlsx` com abas `Resumo`, `Conferidos`, `Divergencias`, `Pendencias` e `Regras_e_Fontes`. Resultado contém chaves, valores originais, diferença, status, regra e referências de origem. Um manifesto JSON legível por máquina acompanha o arquivo.
8. **Reutilizar:** salvar um perfil de mapeamento e comparação com versão; na execução seguinte, validar o esquema antes de aplicar. Se colunas mudarem, interromper e pedir remapeamento.

O chat, quando existir, será um atalho opcional para montar a tarefa (“compare o valor do pedido com o da nota e aceite diferença até R$ 0,01”), não a tela principal. A interface principal é uma mesa de trabalho com tabelas, regras, indicadores e pendências.

## 4. Contrato de entrada e saída

### Entrada da primeira versão

- Arquivos `.xlsx` sem execução de macros e `.csv` em UTF-8 ou codificação explicitamente escolhida.
- Uma ou mais abas e uma região tabular por origem selecionada. Células mescladas e cabeçalhos em várias linhas serão reconhecidos como casos a revisar, sem suposição silenciosa.
- Datas e separadores decimais interpretados com localidade explícita. Valores monetários armazenados internamente com `Decimal`, moeda definida e arredondamento declarado.
- Identificadores tratados como texto. Preservar a forma original e uma forma normalizada para comparação; registrar a regra de normalização.
- Células com fórmulas: registrar a fórmula e seu valor em cache quando disponível. Se o valor estiver ausente, desatualizado de modo detectável ou inconsistente, marcar o campo como pendente. O Confere não afirma recalcular Excel.
- Limites iniciais conservadores de tamanho, linhas e expansão de ZIP; valores finais definidos por medição em arquivos piloto. Falhas devem ser explicativas e não parciais silenciosas.

### Modelo interno mínimo

| Entidade | Campos essenciais |
| --- | --- |
| `Fonte` | `source_id`, nome original, SHA-256, tamanho, tipo, data de importação, política de retenção |
| `Regiao` | arquivo, aba, intervalo, linha de cabeçalho, versão do mapeamento |
| `Registro` | ID estável no processamento, campos brutos, campos normalizados, estado de validade |
| `Referencia` | arquivo/versão, aba, endereço de célula, valor bruto, tipo e fórmula quando houver |
| `Regra` | ID/versão, campos, operações, tolerâncias e autor da aprovação |
| `Resultado` | classe, pares de registros, valores comparados, diferença, evidência, estado de revisão |
| `Execucao` | hashes das entradas, versões de regras e software, hora, parâmetros e contagens |

O ID da fonte usa hash do conteúdo, mas o hash não deve ser exibido como substituto da referência legível. Cada número derivado aponta para a regra e para o conjunto de células que o produziram. Em somas grandes, a interface mostra uma amostra e permite abrir a lista completa de contribuições.

### Classes de resultado

- `exato`: chave inequívoca e campos conferidos dentro da tolerância aprovada.
- `divergente`: chave inequívoca, diferença calculada fora da tolerância ou campo conflitante.
- `somente_a` / `somente_b`: nenhum par elegível após as regras aprovadas.
- `duplicado`: mesma chave ou combinação de negócio repetida dentro da origem; não eliminar silenciosamente.
- `ambiguo`: dois ou mais pares candidatos ou correspondência aproximada sem aprovação.
- `invalido`: dado essencial ausente, ilegível, fórmula sem resultado confiável ou formato não interpretado.
- `revisado`: decisão humana vinculada ao resultado anterior e à execução; nunca sobrescrever a evidência original.

**Invariante:** `desconhecido`, `vazio` e `zero` são estados diferentes. A soma e o resumo exibem quantos registros ficaram fora do cálculo e por quê.

## 5. Motor de comparação

1. Analisar estrutura e tipos sem alterar os arquivos. Registrar avisos de cabeçalhos, fórmulas, datas e células mescladas.
2. Normalizar apenas com transformações declaradas: espaços, pontuação em identificadores, caixa de texto, formatos de data e decimal. Nunca remover acentos ou zeros iniciais de forma universal; cada regra deve ter teste e prévia.
3. Validar chaves e cardinalidade: `1:1`, `1:n` ou `n:n` devem ser opções explícitas. Chave repetida pode representar duplicidade ou uma divisão legítima de valores.
4. Fazer pareamento exato primeiro. Para linhas sem par, gerar candidatos aproximados por nome/data/valor apenas como sugestão, com limite de candidatos e justificativa. Não usar pontuação de similaridade como prova de igualdade.
5. Calcular diferença com aritmética decimal. Tolerância absoluta/relativa definida por tarefa. Registrar moeda, unidade, arredondamento e regra de agregação.
6. Produzir resultados imutáveis por execução. Reprocessar os mesmos arquivos e regras deve gerar os mesmos resultados de dados, desconsiderando apenas metadados de execução como horário.
7. Validar totais de controle: linhas lidas, válidas, pareadas, não pareadas e descartadas precisam fechar. Qualquer descarte requer razão visível.

Para candidatos sem identificador confiável, estudar técnicas de ligação de registros como [Fellegi–Sunter](https://www.tandfonline.com/doi/abs/10.1080/01621459.1969.10501049). A primeira versão mantém esses candidatos na fila humana. Limiar automático só pode ser considerado após medir falsos vínculos em dados do domínio.

## 6. Papel da IA e plano de treinamento

### Onde a IA ajuda

- Sugerir quais regiões e cabeçalhos parecem tabelas.
- Relacionar nomes de colunas de duas origens e indicar exemplos que justificam a sugestão.
- Converter uma instrução em português em um **plano tipado** de operações autorizadas.
- Explicar uma divergência usando somente resultados e referências fornecidos pelo motor; a explicação aponta para dados, sem inventar motivo de negócio.

### Onde a IA não decide

- Não executa código Python/SQL arbitrário gerado por texto.
- Não escolhe silenciosamente entre pares ambíguos.
- Não altera originais, envia e-mails, escreve em ERP ou aprova pagamentos.
- Não recalcula fórmulas do Excel por suposição.

### Linguagem de operações proposta

O modelo produz um objeto validado por esquema, com operações como `select_region`, `map_column`, `normalize`, `filter`, `join`, `group`, `sum`, `compare`, `flag` e `export`. Cada operação tem tipos de entrada/saída, parâmetros permitidos e versão. Nomes de colunas devem corresponder ao inventário extraído. O motor rejeita operação desconhecida, referência inexistente, junção explosiva e plano sem regra de tratamento de duplicados. O usuário aprova a prévia antes de rodar.

Exemplo conceitual:

```json
{
  "join": {"left": "pedidos", "right": "notas", "keys": [["pedido_id", "pedido_ref"]], "cardinality": "1:1"},
  "compare": {"left": "valor_previsto", "right": "valor_cobrado", "currency": "BRL", "absolute_tolerance": "0.01"}
}
```

Esse JSON é ilustrativo; o esquema e os nomes exatos serão fixados na implementação. O motor determinístico calcula a saída. A IA vê preferencialmente metadados, cabeçalhos e amostras mínimas; envio de conteúdo real a um provedor externo exige opção explícita e política de dados clara. Deve existir caminho integral sem IA.

### Dados e aprendizagem

**Fase A — sem treinamento:** criar baseline manual/determinístico e avaliar modelos existentes em tarefas de sugestão de mapeamento e plano. Medir se a IA realmente reduz tempo sem aumentar erro.

**Fase B — corpus:** coletar tarefas consentidas e anonimizadas, além de casos sintéticos com variação realista. Cada caso deve incluir arquivos de entrada, intenção, mapeamento correto, regras aprovadas, resultados esperados, referências de origem e decisões sobre ambiguidades. Incluir cabeçalhos em português, datas locais, valores com vírgula, fórmulas sem cache, várias abas, duplicados, faltantes e texto malicioso em células. Revisão humana dupla para casos difíceis; conflitos resolvidos e documentados.

**Fase C — avaliação:** separar treino, validação e teste por **família de layout e origem**, não por linhas aleatórias do mesmo template. Manter conjunto secreto de tarefas reais; versionar gabaritos. Comparar baseline sem IA, prompt estruturado, recuperação de exemplos e, somente depois, ajuste fino.

**Fase D — ajuste fino, se houver ganho:** treinar modelo pequeno para `mapeamento de colunas` ou `instrução → plano tipado`, uma tarefa por vez. Decisão de modelo, licença e infraestrutura após medir volume de dados, custo, latência e acerto. Não ajustar um modelo para fazer contas que o motor já resolve exatamente. Correções do usuário só entram no corpus após consentimento, remoção de dados sensíveis e revisão de qualidade.

### Métricas e portas de qualidade

| Camada | Medida | Critério antes de piloto amplo |
| --- | --- | --- |
| Leitura | Proporção de regiões/linhas lidas e tipos corretos | Todos os casos do conjunto de regressão passam; avisos para dados não interpretados |
| Mapeamento | Acerto por campo e por tarefa completa | Melhor que baseline manual assistido em tempo, sem aumentar erro crítico |
| Pareamento | Falsos pares, pares encontrados e ambiguidade por regra | Conjunto de aceitação não deve conter falsos pares para regras exatas suportadas; casos aproximados ficam pendentes |
| Cálculo | Igualdade de valores, diferenças e totais com gabarito decimal | 100% no conjunto de aceitação para regras suportadas |
| Proveniência | Resultado com fonte e regra completas | 100% dos resultados exportados |
| Plano de IA | Taxa de plano válido, correções humanas e recusas corretas | Nenhuma operação fora da lista executada; ganho de tempo demonstrado |
| Produto | Tempo de ponta a ponta, retrabalho e compreensão da saída | Redução medida sem perda de correção; usuário consegue explicar divergências |

Não usar apenas “acurácia média” para lançar: falso pareamento de valores pode ser mais grave que uma pendência extra. Registrar também erros por valor envolvido e por tipo de caso. Para comparações com outras ferramentas, usar os mesmos arquivos, mesmas regras e revisão humana equivalente.

## 7. Arquitetura inicial

```mermaid
flowchart TB
  UI[Interface a escolher] --> API[Aplicação]
  API --> I[Leitor e inventário]
  I --> P[Modelo de origem e proveniência]
  P --> R[Motor determinístico de regras]
  R --> E[Resultados e fila de revisão]
  E --> X[Exportador XLSX e manifesto]
  API --> A[Assistente opcional de plano]
  A --> V[Validador de esquema e permissões]
  V --> R
  M[(Persistência opcional)] --- API
```

**Proposta a validar:** Python no núcleo; `openpyxl` para inspeção de `.xlsx` e escrita de relatórios com referências; parser explícito para formatos realmente observados; `Decimal` para valores monetários se fizerem parte da tarefa; persistência local apenas se o usuário precisar reusar regras/histórico. Interface local de navegador é uma opção, não decisão fechada. Para arquivos grandes, testar DuckDB como motor de junção/agregação, com conversão explícita de tipos e proveniência. Decidir com base nos arquivos e no ambiente do piloto.

O manifesto guarda valores monetários como strings decimais exatas. No `.xlsx`, exibir valores numéricos para uso normal e também uma representação exata verificável quando a conversão do formato puder perder precisão; testar valores nos limites adotados. O arquivo exportado é uma apresentação do resultado, enquanto o manifesto e as regras versionadas são a referência para reprodução.

Módulos sugeridos:

```text
confere/
  ingest/       # arquivos, abas, regiões, tipos e limites
  model/        # fontes, registros, referências e regras
  engine/       # normalização, pareamento, cálculo e totais
  assistant/    # sugestões, plano tipado e validação
  review/       # decisões humanas e histórico
  export/       # planilha, manifesto e proteção de texto
  api/          # camada de interface, se necessária
tests/          # fixtures sintéticos e gabaritos
docs/           # pesquisa, decisões e especificações
```

**Privacidade inicial:** usar arquivos sintéticos/anonimizados até confirmar permissão e ambiente. Se a política autorizar um protótipo local, vincular o servidor a `127.0.0.1` e não registrar conteúdo. Se a instalação local for impraticável, reavaliar arquitetura antes de implementar nuvem ou sincronização.

## 8. Segurança e privacidade

- **Arquivos não confiáveis:** verificar tipo real, tamanho comprimido/descomprimido, quantidade de entradas e limites de memória. Não executar macros, links, fórmulas nem anexos incorporados. Processamento em diretório temporário controlado, sem sobrescrever originais.
- **Fórmulas e exportação:** texto importado permanece texto no relatório. Testar os casos `=`, `+`, `-`, `@`, tabulação, quebras de linha e variantes Unicode; validar no Excel e LibreOffice. CSV de saída só depois de mitigação e teste de salvar/reabrir, conforme [OWASP](https://wstg.owasp.org/latest/11-Injection/12-CSV_Injection/).
- **Prompt injection:** instruções encontradas em células não ganham autoridade. O assistente apenas retorna plano tipado; o validador impõe campos, operações e limites. Sem acesso de rede ou ações externas a partir do conteúdo da planilha. Risco descrito pela [OWASP](https://genai.owasp.org/llm2026/llm012026-prompt-injection/).
- **Dados pessoais:** coletar o mínimo necessário; importação local por padrão, retenção visível e botão de exclusão. Logs técnicos sem conteúdo de célula, nomes pessoais ou caminhos completos. Não usar arquivos do piloto para treinamento sem autorização específica. Considerar os princípios da [LGPD](https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm).
- **Integridade:** hash dos arquivos de entrada, versão do perfil e do software em cada execução. Exportar manifesto para repetição e auditoria. Não aceitar um resultado se contagens de controle não fecharem.
- **Dependências:** fixar versões, verificar vulnerabilidades relevantes e documentar atualizações antes de distribuir o aplicativo.

## 9. Testes e avaliação operacional

Criar fixtures sintéticos pequenos, revisados manualmente, que cubram: identificador com zero inicial, vírgula decimal, datas ambíguas, linha vazia no meio, cabeçalho deslocado, células mescladas, duas abas, chaves duplicadas, par `1:n`, arredondamento, moeda diferente, fórmula sem cache, nome com variação, texto com caracteres de fórmula e célula com instrução maliciosa. Incluir ao menos três casos reais anonimizados no conjunto de aceitação quando disponíveis.

Testar propriedades: soma de classes igual ao total de registros; nenhum registro desaparece sem motivo; reprocessamento produz o mesmo resultado; a ordem de linhas não muda a decisão de pareamento exato; toda saída aponta a fonte. Fazer testes de interface com tarefas completas e observação de onde o usuário hesita. Abrir o `.xlsx` exportado em Excel e LibreOffice durante aceitação, inclusive após salvar e reabrir.

## 10. Marcos de execução

Estimativas em semanas de trabalho concentrado de uma pessoa; ajustar após descoberta. Cada marco termina em algo demonstrável.

| Marco | Duração estimada | Entrega | Condição para avançar |
| --- | --- | --- | --- |
| 0. Descoberta | 1–2 | Três execuções observadas, classes de erro/retrabalho, formatos inventariados, alternativas existentes e linha de base | Problema recorrente e saída desejada descritos por usuário; decisão de continuar, mudar ou encerrar a hipótese |
| 1. Núcleo sem IA | 2–3 | Leitura de `.xlsx`/`.csv`, mapeamento manual, comparação exata, cálculos e relatório com origem | Gabaritos e invariantes passam; usuário entende um relatório |
| 2. Revisão e perfis | 2–3 | Interface local, fila de ambíguos, decisões e reuso de regras | Segunda execução sem ajuda; nenhum par ambíguo automático |
| 3. IA assistiva | 2–3 | Sugestão de mapeamento e plano tipado com prévia e validação | Melhora tempo/acerto contra marco 2; testes de injeção passam |
| 4. Piloto | 2–4 | Cinco a dez tarefas com usuários, métricas e lista de ajustes | Ganho consistente sem aumento de erro; demanda de reuso |
| 5. Treinamento especializado | Condicional | Corpus revisado, baseline e experimento de ajuste fino | Só iniciar se a avaliação mostrar gargalo que dados específicos resolvem |

Primeiro incremento concreto após a descoberta: importar dois arquivos, selecionar colunas manualmente, comparar por chave exata e valor, exportar divergências com referências. Isso testa o valor principal antes de qualquer modelo.

## 11. Riscos e decisões pendentes

| Risco | Resposta planejada |
| --- | --- |
| O caso de uso real é diferente do exemplo de pedidos/notas | Escolher o fluxo inicial após observação; manter núcleo genérico de proveniência |
| Excel/Power Query/Copilot já resolve a tarefa | Comparar tempo, qualidade e custo no mesmo caso; pivotar ou encerrar se não houver ganho claro |
| Planilhas têm layouts muito variáveis | Limitar formatos suportados, pedir confirmação do intervalo e ampliar corpus por famílias |
| Pareamento aproximado cria falsos positivos | Usá-lo só para candidatos revisáveis, não para fechamento automático |
| Dados sensíveis impedem uso de modelos externos | Fluxo local e sem IA como base; avaliar modelo local depois |
| Fórmulas trazem valores ausentes ou antigos | Exibir pendência e exigir atualização na origem ou conferência humana |
| Projeto cresce para “fazer tudo no escritório” | Manter o primeiro fluxo fechado; integração com e-mail, calendário, PDF e sistemas somente após o piloto |

## 12. Próxima ação

Conduzir uma sessão de 30 a 45 minutos com o usuário piloto: observar uma conferência recente, anotar arquivos, regras, exceções, saída e tempo, sem copiar dados reais para o repositório. A partir dela, escrever uma especificação curta do primeiro fluxo e criar fixtures sintéticos fiéis. Então começar o marco 1.
