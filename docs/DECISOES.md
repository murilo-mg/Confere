# Decisões iniciais e descoberta

Estas são hipóteses de produto, não fatos já validados com usuários.

| Tema | Escolha inicial | Motivo | Como validar |
| --- | --- | --- | --- |
| Tarefa inicial | Conferir registros entre arquivos recorrentes | É frequente, mensurável e exige rastreabilidade | Observar três execuções reais de uma tarefa administrativa |
| Público inicial | Pessoa administrativa que recebe planilhas de fontes diferentes | Contexto descrito pelo criador do projeto | Entrevistar o irmão e mais duas pessoas com rotina semelhante |
| Interface | Aplicação local no navegador | Facilita importar, mapear e revisar tabelas sem distribuir dados | Teste acompanhado com arquivos anonimizados |
| Entrada | `.xlsx` e `.csv` | Formatos comuns e suficientes para testar valor | Levantar tipos e tamanhos reais dos arquivos |
| Saída | Novo `.xlsx` com resumo, correspondências e pendências | Pode ser entregue e auditado no fluxo atual | Ver se o usuário consegue explicar uma divergência usando a saída |
| IA | Assistência ao mapeamento e à formulação da tarefa | Reduz configuração manual sem confiar cálculos a texto gerado | Comparar com fluxo sem IA em tempo, acerto e correções |
| Treinamento | Adiado até existir conjunto de avaliação e ganho demonstrado | Evita treinar um modelo sem tarefa e métrica claras | Rodar avaliação de modelos existentes contra baseline determinístico |

## Perguntas para a primeira entrevista

1. Qual conferência você fez mais de duas vezes no último mês? Que arquivos recebeu e qual resultado precisava entregar?
2. Qual exemplo recente demorou mais? Peça para demonstrar as etapas, sem coletar dados pessoais de terceiros sem autorização.
3. Como você decide que dois registros são o mesmo? Quais exceções são comuns?
4. O que acontece quando um valor está errado ou uma linha não aparece? Quem decide a correção?
5. Quantos arquivos, abas e linhas existem normalmente? Há fórmulas, células mescladas, tabelas dinâmicas ou macros?
6. Onde o resultado é usado? Qual formato de entrega e qual informação precisa aparecer para ser confiável?
7. A empresa permite processamento local, nuvem ou integração com sistemas? Quais dados não podem sair do computador?
8. Quanto tempo a tarefa leva hoje? Quantos erros precisam ser corrigidos depois?

## Evidências necessárias antes de ampliar o escopo

- Cinco a dez casos de conferência, anonimizados ou sintéticos fiéis ao formato real, com resultado correto revisado por uma pessoa da área.
- Um inventário dos layouts de entrada e das regras efetivamente usadas.
- Uma medição do tempo atual e do tempo com o Confere, incluindo a revisão das pendências.
- Registro dos falsos pareamentos, divergências perdidas e casos em que o usuário não conseguiu rastrear a origem.

Se o fluxo real observado for, por exemplo, ponto e folha de pagamento, estoque ou compras, o caso de uso do primeiro protótipo deve mudar para esse fluxo. A arquitetura de proveniência e revisão continua aplicável.
