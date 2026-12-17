# Revisão: quais erros o Confere pretende tratar

Atualizado em 17 de dezembro de 2026. Esta revisão separa falhas encontradas na literatura, erros que o primeiro protótipo poderia sinalizar e erros que permanecem fora de alcance. As taxas dos estudos não devem ser aplicadas diretamente a outra equipe ou planilha.

## Síntese

O plano anterior juntava três objetivos sob “conferência”: arrumar estrutura, comparar registros e explicar divergências. São trabalhos diferentes. Além disso, Excel já inclui recursos de limpeza com IA, Power Query faz junções e fuzzy matching, e Copilot oferece habilidades de reconciliação contábil em certas modalidades. Uma ferramenta genérica de limpeza/conciliação não é uma proposta diferenciada por si só.

A hipótese mais defensável para testar é mais estreita: **ajudar a pessoa a repetir uma conferência específica, sem perder linhas ou misturar registros, e mostrar evidências para investigar cada exceção**. Isso ainda não está validado; o processo pode ser resolvido por uma configuração de Excel ou não ser um problema relevante para o usuário.

## Classes de erro, evidência e resposta possível

| Classe | Exemplos | Resposta possível do Confere | Limite |
| --- | --- | --- | --- |
| Erro de entrada | Dígito trocado, valor digitado na linha errada, data incorreta, campo omitido | Comparar com outra fonte autorizada, apontar campo divergente e origem | Se as duas fontes repetem o erro, não há evidência suficiente para saber o valor correto |
| Registro ausente ou repetido | Compra sem nota, linha duplicada, lançamento que só aparece num arquivo | Classificar como somente em A/B ou candidato duplicado; preservar linhas e contagens | Chave repetida pode ser legítima por parcelas, itens ou rateio; exige regra do negócio |
| Tipos e formatos inconsistentes | CNPJ como número, zeros iniciais perdidos, moeda como texto, datas ambíguas, espaços | Sinalizar tipo suspeito, preservar texto original, pedir interpretação e mostrar prévia | Não corrigir automaticamente quando duas interpretações forem plausíveis |
| Erro de fórmula | Referência errada, fórmula copiada incorretamente, intervalo ou sinal incorreto, cache antigo | Registrar fórmula/cache quando disponível; sinalizar valores sem base confiável; verificar totais especificados | Não promete provar a fórmula correta nem recalcular todos os recursos do Excel |
| Regra ou entendimento incorreto | Comparar total com subtotal, usar período errado, tolerância imprópria, fornecedor homônimo | Exigir confirmação de colunas, período, chave, cardinalidade e tolerância; exibir a regra | Não conhece política comercial ou contábil que não foi fornecida |
| Pareamento incorreto | Nome parecido seleciona empresa diferente; chave repetida cria junção muitos-para-muitos | Pareamento exato sob regra aprovada; sugestões aproximadas ficam para revisão | Similaridade não prova identidade nem autoriza conciliação automática |
| Interpretação da planilha | Cabeçalho deslocado, várias tabelas numa aba, linha de total tratada como dado, aba errada | Prévia da região, seleção manual e contagem de linhas descartadas | Deve avisar quando não determinar a região, sem adivinhar silenciosamente |
| Falta de rastreabilidade | Relatório não identifica arquivo/linha de origem nem a regra aplicada | Guardar arquivo, aba, célula, regra, valores e versão da execução | Coordenada mostra de onde veio o dado, mas não prova que o dado está correto |
| Risco de segurança | Valor exportado como fórmula; célula contém instruções maliciosas para um modelo | Exportar texto como texto e restringir plano da IA a operações validadas | Comportamento varia por aplicativo; cada formato precisa de validação própria |

## Evidência e limites

- [Panko e Sprague, “Hitting the Wall” (1998)](https://www.sciencedirect.com/science/article/abs/pii/S0167923697000389) estudam criação/inspeção de modelos de planilha. A revisão crítica de [Panko (2008)](https://www.sciencedirect.com/science/article/pii/S0167923608001127) discute diferenças metodológicas entre experimentos, auditorias de campo e medidas de erro. Não importar percentuais desses estudos para o piloto.
- [Bishop e McDaid (2007)](https://arxiv.org/abs/0802.3479) observaram profissionais e estudantes corrigindo erros; inspeção de células se associou à quantidade de erros corrigidos na tarefa. Isso justifica medir o processo de revisão, não define a interface correta.
- [Ragavan, Sarkar e Gordon, CHI 2021](https://www.microsoft.com/en-us/research/publication/spreadsheet-comprehension-guesswork-giving-up-and-going-back-to-the-author/) estudaram 15 pessoas lendo planilhas de terceiros. O grupo gastou aproximadamente 40% do tempo buscando contexto e 12 de 15 participantes recorreram ao autor para esclarecimentos. É uma pista para testar contexto e proveniência, não uma estimativa universal.
- [SpreadsheetBench, NeurIPS 2024](https://proceedings.nips.cc/paper_files/paper/2024/hash/ac840df270ac537dd74530a15c332684-Abstract-Datasets_and_Benchmarks_Track.html) contém 912 instruções reais de fóruns e 2.729 casos de teste, incluindo múltiplas tabelas e estruturas não convencionais. Mede tarefas gerais, não a rotina local do Confere.
- [SpreadsheetBench 2 Verified (dez. 2026)](https://spreadsheetbench.github.io/blog/spreadsheetbench-2-verified/) foi reduzido de 321 para 247 tarefas após revisão de entradas, instruções, gabaritos e recálculo. É um alerta para validar cuidadosamente os próprios gabaritos.
- [Power Query](https://support.microsoft.com/en-us/excel/merge-queries-power-query) já faz joins e fuzzy match. O [Copilot no Excel](https://support.microsoft.com/en-us/excel/copilot/copilot-in-excel-built-in-skills) documenta reconciliação e a [limpeza de dados](https://support.microsoft.com/en-gb/excel/copilot/copilot-in-excel-plugins) propõe correções para formatos, espaços e duplicados. Disponibilidade depende do ambiente e licença do usuário.

## Revisões feitas no plano

1. Pedidos/notas virou exemplo; o primeiro caso será escolhido por observação.
2. Local-first deixou de ser requisito fechado até conhecer política e ambiente.
3. O escopo separa classes de erro. Um comparador pode sinalizar diferenças, mas não descobre automaticamente a verdade, fraude ou qualquer erro de fórmula.
4. Power Query e Copilot entram como alternativas a comparar. Se resolverem com qualidade e tempo semelhantes, a hipótese precisa mudar.
5. Pareamento aproximado permanece como sugestão para revisão, sem limiar automático inicial.
6. Métricas devem separar falsos pares, erros críticos, linhas perdidas e dados não interpretados; tempo sozinho não basta.

## Fontes

- [OWASP: CSV Injection](https://wstg.owasp.org/latest/11-Injection/12-CSV_Injection/)
- [OWASP: Prompt Injection 2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/)
