# Decisões revisadas e descoberta

Revisão baseada em pesquisa publicada em 17 de dezembro de 2026. As evidências confirmam que planilhas podem conter erros e que ler planilhas de outras pessoas pode exigir esforço; elas **não provam** que o fluxo do irmão do criador tem esses problemas, nem que Confere tem vantagem sobre Excel/Power Query/Copilot. As escolhas abaixo são hipóteses de trabalho até observação do processo real.

| Tema | Decisão revisada | Motivo | Como validar |
| --- | --- | --- | --- |
| Problema | Investigar primeiro retrabalho e erros em uma tarefa concreta; não presumir que todo usuário precisa “conciliar planilhas” | Estudos apontam erros de fórmula, entrada e compreensão, mas as taxas variam conforme amostra, tarefa e método | Observar tarefas e registrar um erro ou retrabalho real, sua causa, impacto e detecção |
| Tarefa inicial | Escolher uma conferência recorrente somente depois de observar o trabalho; compras/notas é apenas um exemplo | Pesquisa de planilhas e benchmarks não demonstra qual processo ocorre no emprego do irmão | Ver três execuções recentes e escolher a de maior frequência, custo de erro e repetibilidade |
| Público | Começar pelo irmão como participante de descoberta; ainda não definir segmento de mercado | O contexto informado é uma pessoa, não evidência de um segmento amplo | Testar o mesmo problema com duas ou três pessoas em funções semelhantes |
| Erros no escopo | Primeira versão pode tratar diferenças, registros ausentes, duplicados, formatos/tipos inconsistentes e rastreabilidade. Não prometer encontrar todo erro de fórmula, erro de origem ou fraude | Esses problemas têm métodos e sinais distintos; um comparador de tabelas não os detecta todos | Criar taxonomia dos erros que realmente aparecem e associar cada erro a teste reproduzível |
| Alternativas | Comparar com Excel, Power Query e recursos Copilot disponíveis para o usuário | Microsoft já oferece junções, fuzzy matching, limpeza e habilidades de conciliação; alguns recursos dependem de licença/implantação | Usar a mesma tarefa e arquivos nas alternativas, medir tempo, correções e resultado |
| Diferencial a testar | Evidência por linha/célula, regras repetíveis e revisão clara de ambiguidades | Pesquisa de compreensão indica busca por contexto e uso de suposições; proveniência é uma abordagem técnica consolidada | Pedir ao usuário para explicar casos encontrados sem ajuda e medir o tempo de investigação |
| Interface | Adiar a escolha de app local até verificar ambiente e política da empresa; prototipar o fluxo de revisão | Local-first favorece privacidade, mas pode aumentar instalação e não foi pedido explicitamente pelo usuário final | Perguntar quais ferramentas são permitidas e testar protótipo no ambiente real |
| Entrada e saída | Priorizar o formato realmente usado. `.xlsx` é provável; CSV, outros formatos e manifesto são opções, não requisitos confirmados | Suportar formatos traz custo de parsing, tipos, fórmulas e compatibilidade | Inventariar arquivos, tamanhos, abas, fórmulas e o formato que o destinatário exige |
| IA | Começar com fluxo manual/determinístico. Só adicionar sugestão de mapeamento se ela reduzir esforço sem aumentar erro | Tarefas determinísticas são verificáveis; Copilot já oferece assistência semelhante; benchmark não garante confiabilidade na rotina local | Comparar lado a lado tempo, acerto, correções e confiança com e sem IA |
| Treinamento | Manter adiado; não incluir treinamento fino na primeira versão | Treinar exige dados representativos, licença/consentimento e conjunto de teste sem vazamento | Considerar ajuste fino apenas quando um erro repetido da IA for identificado e corrigível com exemplos |
| Privacidade | Começar com dados sintéticos ou anonimizados e obter autorização para qualquer arquivo real | Arquivos administrativos podem conter dados pessoais e dados da empresa | Confirmar política e consentimento antes de acessar ou copiar arquivos |

## Perguntas para a primeira observação/entrevista

1. Qual conferência você fez mais de duas vezes no último mês? Que arquivos recebeu e qual resultado precisava entregar?
2. Qual exemplo recente demorou mais? Peça para demonstrar as etapas, sem coletar dados pessoais de terceiros sem autorização.
3. Como você decide que dois registros são o mesmo? Quais exceções são comuns?
4. O que acontece quando um valor está errado ou uma linha não aparece? Quem decide a correção?
5. Quantos arquivos, abas e linhas existem normalmente? Há fórmulas, células mescladas, tabelas dinâmicas ou macros?
6. Onde o resultado é usado? Qual formato de entrega e qual informação precisa aparecer para ser confiável?
7. A empresa permite processamento local, nuvem ou integração com sistemas? Quais dados não podem sair do computador?
8. Quanto tempo a tarefa leva hoje? Quantos erros precisam ser corrigidos depois?

## Evidências necessárias antes de ampliar o escopo

- Pelo menos três tarefas observadas; depois, cinco a dez casos de avaliação anonimizados ou sintéticos fiéis, com resultado correto revisado por pessoa da área.
- Um inventário dos layouts de entrada e das regras efetivamente usadas.
- Uma medição do tempo atual e do tempo com o Confere, incluindo a revisão das pendências.
- Registro das falhas reais por classe: valor digitado errado, registro ausente/duplicado, tipo ou formato incorreto, fórmula incorreta, regra de negócio mal interpretada, pareamento falso e origem difícil de rastrear. Não misturar essas classes em uma única “taxa de erro”.
- Comparação justa contra a ferramenta atual do usuário, incluindo Power Query e Copilot se disponíveis e autorizados.

Se o fluxo observado for, por exemplo, ponto e folha, estoque, compras ou outro, escolher aquele caso em vez de manter o exemplo de pedidos/notas. Se Excel ou Power Query já resolver com tempo e qualidade semelhantes, reduzir o escopo para uma lacuna ainda observada ou abandonar essa hipótese. Proveniência e revisão são princípios úteis para casos auditáveis, mas também devem provar valor no teste.
