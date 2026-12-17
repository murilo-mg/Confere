# Pesquisa que orienta o Confere

Revisão em **17 de dezembro de 2026**. Priorizamos trabalhos originais, documentação oficial e páginas das editoras. Os estudos abaixo sustentam decisões de projeto; não provam demanda comercial pelo Confere. Métricas de benchmark se referem às versões citadas.

## O que já existe

| Fonte | Evidência verificada | Implicação |
| --- | --- | --- |
| [Microsoft Power Query: combinar consultas](https://support.microsoft.com/en-us/excel/combine-multiple-queries-power-query) e [correspondência aproximada](https://support.microsoft.com/en-us/excel/create-a-fuzzy-match-power-query) | O Excel já junta tabelas e oferece fuzzy matching. | Mesclar arquivos é uma função básica do mercado, não o diferencial. |
| [Copilot no Excel: recursos de contabilidade](https://support.microsoft.com/en-us/excel/copilot/copilot-in-excel-built-in-skills) e [limpeza de dados](https://support.microsoft.com/en-gb/excel/copilot/copilot-in-excel-plugins) | A documentação descreve reconciliação contábil e limpeza de espaços, formatos/tipos, duplicados e datas, com sugestões revisáveis; recursos e disponibilidade dependem do ambiente. | Comparar com a instalação/licença disponível. A hipótese do Confere pode ser invalidada se a ferramenta existente cobrir a tarefa com qualidade e tempo equivalentes. |
| [Copilot no Excel: habilidades personalizadas](https://support.microsoft.com/en-us/excel/copilot/copilot-in-excel-skills) | Usuários podem definir procedimentos recorrentes. | Repetir regras aprovadas entre períodos é requisito importante; não basta um chat. |
| [Copilot no Excel: disponibilidade](https://support.microsoft.com/en-us/excel/copilot/get-started-with-copilot-in-excel) | Recursos e modos de edição dependem de assinatura e implantação. | O piloto deve comparar alternativas realmente disponíveis no ambiente do usuário, inclusive Excel puro. |

**Leitura de produto:** há concorrência forte, inclusive em limpeza de dados e reconciliação. A oportunidade plausível, ainda a validar, é apoiar um procedimento específico que seja difícil de repetir e auditar no ambiente do usuário. Português, origem por célula e operação local são hipóteses de diferenciação, não evidência de vantagem. Não afirmar superioridade antes de comparar na mesma tarefa.

## Artigos e estudos

| Trabalho | Achado relevante | Decisão no Confere |
| --- | --- | --- |
| [SpreadsheetBench, NeurIPS 2024](https://proceedings.nips.cc/paper_files/paper/2024/hash/ac840df270ac537dd74530a15c332684-Abstract-Datasets_and_Benchmarks_Track.html) | Reúne 912 perguntas reais de fóruns de Excel e evidencia a variedade dos problemas de manipulação de planilhas. | Criar corpus de tarefas reais e testar layouts diversos, não apenas tabelas limpas geradas para demonstração. |
| [SpreadsheetBench 2 Verified, dez. 2026](https://spreadsheetbench.github.io/blog/spreadsheetbench-2-verified/) | Revisão do benchmark de fluxos empresariais com 247 tarefas validadas; autores corrigiram problemas de instrução e avaliação. | Versionar tarefas e gabaritos; revisar a qualidade do avaliador antes de comparar modelos. |
| [Spreadsheet Comprehension, CHI 2021](https://www.microsoft.com/en-us/research/publication/spreadsheet-comprehension-guesswork-giving-up-and-going-back-to-the-author/) | Estudo qualitativo de 15 pessoas: participantes gastaram aproximadamente 40% do tempo buscando contexto; 12 de 15 recorreram ao autor para esclarecimentos. Amostra pequena e tarefa específica. | Testar se exibir contexto e origem reduz buscas e suposições no fluxo concreto; não assumir que a mesma proporção vale para o piloto. |
| [SpreadsheetLLM, EMNLP 2024](https://www.microsoft.com/en-us/research/publication/encoding-spreadsheets-for-large-language-models/) | A estrutura bidimensional e os layouts flexíveis dificultam enviar planilhas diretamente a modelos de linguagem; propõe uma representação compacta. | Extrair mapa de abas, regiões, cabeçalhos, tipos e amostras limitadas para a IA. Guardar coordenadas de origem. |
| [FLAME, Microsoft Research](https://www.microsoft.com/en-us/research/publication/flame-a-small-language-model-for-spreadsheet-formulas/) | Modelo especializado em fórmulas usa dados e tokenização próprios. | Treinamento especializado pode ser uma linha futura, se o conjunto de tarefas exigir fórmulas; não é a primeira aposta. |
| [TableTalk, Microsoft Research](https://www.microsoft.com/en-us/research/publication/tabletalk-scaffolding-spreadsheet-development-with-a-language-agent/) | Estuda apoio incremental ao desenvolvimento de planilhas, a partir de usuários e modelos reais. | Mostrar etapas e permitir correções locais, em vez de executar uma transformação opaca de uma vez. |
| [ColDeco, Microsoft Research](https://www.microsoft.com/en-us/research/wp-content/uploads/2023/07/Inspection_Tools_for_End_User_Programming_in_Spreadsheets-3.pdf) | Ferramentas de inspeção ajudam usuários a verificar código gerado por IA em planilhas. | Exibir regra, entradas e efeito de cada transformação antes de aplicar. |
| [Why and Where: A Characterization of Data Provenance, ICDT 2001](https://homepages.inf.ed.ac.uk/opb/papers/ICDT2001.pdf) | Distingue por que um resultado existe de onde vieram seus dados. | Guardar linhagem do resultado e coordenadas de origem, inclusive para valores agregados. |
| [A Theory for Record Linkage, Fellegi e Sunter, JASA 1969](https://www.tandfonline.com/doi/abs/10.1080/01621459.1969.10501049) | Formula o pareamento de registros com decisões de vínculo, não vínculo e revisão conforme evidências e erros. | Separar pareamento exato de candidatos incertos; estudar limiares somente depois de obter exemplos rotulados do domínio. |
| [Guidelines for Human-AI Interaction, CHI 2019](https://www.microsoft.com/en-us/research/wp-content/uploads/2019/01/Guidelines-for-Human-AI-Interaction-camera-ready.pdf) | Propõe 18 diretrizes avaliadas para sistemas com IA, incluindo correção e controle pelo usuário. | Fazer a IA propor, permitir editar e deixar claro o que está pendente. |
| [NIST AI Risk Management Framework](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) | Recomenda definir supervisão humana, medir desempenho no contexto de uso e documentar riscos. | Avaliar o assistente no fluxo real e registrar falhas por impacto, não apenas uma nota média. |
| [A critical review of the literature on spreadsheet errors, Panko (2008)](https://www.sciencedirect.com/science/article/pii/S0167923608001127) | Revisa evidências de erro e aponta diferenças entre experimentos de desenvolvimento, auditorias de campo e métodos de contagem. | Não extrapolar taxas publicadas para a rotina do irmão; medir erros reais e gravidade no contexto local. |
| [Bishop e McDaid, comportamento na detecção/correção, EuSpRIG 2007](https://arxiv.org/abs/0802.3479) | Estudo com profissionais e estudantes encontrou associação entre inspeção de células e erros corrigidos na tarefa observada. | Tornar a revisão investigável e medir onde o usuário olha; não tomar a amostra como especificação da interface. |
| [Panko e Sprague, “Hitting the Wall” (1998)](https://www.sciencedirect.com/science/article/abs/pii/S0167923697000389) | Experimentos com modelos de planilha indicam erros em tarefas de criação/inspeção, mas não representam todo trabalho administrativo. | Usar como evidência de possibilidade de erro, sem importar percentuais para o produto ou usuário. |

Os benchmarks de 2026 têm foco forte em edição e modelos financeiros. Eles indicam dificuldades de agentes em planilhas complexas, mas não medem diretamente a tarefa administrativa específica do Confere. O corpus do produto terá de medir essa tarefa.

## Livros para orientar a execução

| Livro | Aplicação prática |
| --- | --- |
| [Designing Data-Intensive Applications, 2ª ed., Kleppmann e Riccomini, O’Reilly, 2026](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781098119058/) | Modelagem de dados, transformação reprodutível, integridade e escolhas de arquitetura. Ler capítulos de modelos, processamento em lote e confiabilidade quando o motor de dados estiver sendo projetado. |
| [Fundamentals of Data Engineering, Reis e Housley, O’Reilly, 2022](https://www.oreilly.com/library/view/fundamentals-of-data/9781098108298/) | Pensar o ciclo completo de ingestão, transformação, qualidade, armazenamento e governança. Útil no desenho do pipeline de arquivos. |
| [Designing Machine Learning Systems, Chip Huyen, O’Reilly, 2022](https://www.oreilly.com/library/view/designing-machine-learning/9781098107956/) | Definição de métricas, conjuntos de avaliação, mudanças de distribuição e monitoramento. Essencial antes de ajustar um modelo. |
| [Human-Centered AI, Ben Shneiderman, Oxford, 2022](https://academic.oup.com/book/41126) | Autonomia do usuário, confiabilidade e revisão humana. Ler junto dos testes de interface com profissionais administrativos. |

## Segurança, privacidade e limites de formato

| Fonte | Risco ou limite | Medida planejada |
| --- | --- | --- |
| [OWASP: CSV Injection](https://wstg.owasp.org/latest/11-Injection/12-CSV_Injection/) | Campos exportados podem virar fórmulas ao abrir uma planilha; uma proteção pode falhar após salvar e reabrir no Excel. | Exportar texto como texto em `.xlsx`, testar os programas de destino e reabertura; limitar CSV até haver tratamento validado. |
| [OWASP: Prompt Injection, edição 2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) | Texto de células e arquivos pode conter instruções adversárias para um modelo. | Tratar planilhas como dados não confiáveis; saída da IA deve obedecer a esquema e operações permitidas; sem ferramentas externas privilegiadas. |
| [Lei 13.709/2018, texto compilado](https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm) | Dados pessoais exigem atenção à finalidade, necessidade e qualidade. | Processar o mínimo necessário, preferir operação local, permitir exclusão de arquivos e não registrar valores sensíveis em telemetria. Consultar orientação especializada antes de uso empresarial. |
| [openpyxl: fórmulas](https://openpyxl.readthedocs.io/en/stable/simple_formulae.html) | `openpyxl` não calcula fórmulas. | Não tratar fórmula sem valor em cache como número confiável; sinalizar pendência. |
| [openpyxl: modo otimizado](https://openpyxl.readthedocs.io/en/stable/optimized.html) | Leitura em fluxo depende de dimensões corretas declaradas pela planilha. | Conferir limites reais da aba e testar arquivos com metadados ruins. |
| [DuckDB: extensão Excel](https://duckdb.org/docs/current/core_extensions/excel) | Lê `.xlsx`, mas infere tipos e intervalos por padrão; não lê `.xls`. | Não depender da inferência automática para valores financeiros ou IDs; escolher intervalo e tipos explicitamente. |

## Tendências e conclusão de pesquisa

1. **Automação dentro do Excel está aumentando.** Power Query e Copilot já cobrem junção, análise, reconciliação e rotinas reutilizáveis. Implicação: validar o Confere em um problema estreito e comparar com essas alternativas.
2. **A avaliação está migrando de comandos isolados para fluxos completos.** A atualização do SpreadsheetBench 2 mostra tanto o interesse no tema quanto a dificuldade de medir corretamente. Implicação: medir o arquivo final, a decisão sobre exceções e o tempo humano, não somente se uma resposta parece boa.
3. **Inspeção e controle humano são parte do produto.** Pesquisa de proveniência, interação humano-IA e inspeção de planilhas sustenta uma interface de revisão. Implicação: o resultado deve ser auditável linha a linha.
4. **Modelos especializados são possíveis, mas dependem de dados de tarefa.** FLAME mostra o valor de dados e representação específicos. Implicação: primeiro coletar exemplos consentidos e construir avaliação; treinar depois se superar o baseline.

Essas tendências são inferências a partir das fontes listadas; ainda falta pesquisa de campo com o público do Confere.
