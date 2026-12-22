# Pesquisa aplicada — Dia 2 (22/12/2026)

A pesquisa foi restrita a escolhas que afetam a ingestão e a fidelidade da
conferência. Documentação primária, código de bibliotecas, trabalhos revisados
por pares quando disponíveis e testes locais complementam-se; referências
não equivalem a prova de segurança nem de adequação a documentos reais.

## Evidência, decisão e teste

| Fonte | O que ela esclarece | Decisão no Confere / como verificar |
|---|---|---|
| [Python 3.12 — csv](https://docs.python.org/3.12/library/csv.html) | O dialeto depende do produtor, e linha física não é registro lógico. | Dialeto confirmado, newline preservada e lexer adicional para recusar aspas malformadas; testar BOM, CP1252, CRLF, quebra dentro da célula, escrita/leitura gerada por Hypothesis. |
| van den Burg, Nazábal e Sutton, [Wrangling messy CSV files by detecting row and type patterns](https://doi.org/10.1007/s10618-019-00646-y), Data Mining and Knowledge Discovery (2019); [CleverCSV](https://github.com/alan-turing-institute/CleverCSV) | Inferir dialeto com padrões de linhas e tipos pode ser útil em arquivos desorganizados. | Não inferir sem confirmação nesta versão. Possível sugestão futura, nunca decisão financeira automática; testar corpus verdadeiro separado da seleção. |
| [openpyxl — modo otimizado](https://openpyxl.readthedocs.io/en/stable/optimized.html) e [código do leitor](https://openpyxl.readthedocs.io/en/stable/_modules/openpyxl/worksheet/_reader.html) | Leitura otimizada pode depender de dimensões informadas pelo produtor; a implementação converte números em int/float. | Ler coordenadas e lexemas diretamente do XML; openpyxl apenas para identificação de formatos. Testar dimensões incorretas, células esparsas e decimais longos, sem round-trip pelo float. |
| Microsoft Learn — [células](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/how-to-retrieve-the-values-of-cells-in-a-spreadsheet), [fórmulas](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-formulas), [shared strings](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-the-shared-string-table), [abas](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-sheets) | O tipo, os valores armazenados e as referências são separados; fórmula pode ter cache anterior. | Resolver strings e coordenadas, preservar lexema numérico, marcar fórmula pendente e ignorar cache; rejeitar partes e construções ambíguas. |
| [openpyxl — datas e horários](https://openpyxl.readthedocs.io/en/stable/datetime.html); Microsoft — [sistemas de datas](https://support.microsoft.com/en-us/office/date-systems-in-excel-e7fe7167-48a9-4b96-bb53-5612a800b487) | Épocas 1900/1904, peculiaridade de 29/02/1900 e duração. | Verificar época; registrar data, hora, duração e datetime separadamente; recusar data fictícia. |
| [Microsoft — especificações e limites do Excel](https://support.microsoft.com/en-us/office/excel-specifications-and-limits-1672b34d-7043-467e-8e27-269d656771c3) | A precisão original do Excel pode ter sido perdida antes da leitura. | Decimal preserva o valor armazenado, não recupera dígitos perdidos nem apresentação visual. Identificadores numéricos exigem correção na fonte. |
| [python-calamine](https://github.com/dimastbk/python-calamine) e [calamine](https://github.com/tafia/calamine) | Leitores rápidos em Rust, porém abstração de valores e comportamento de áreas vazias exigem cuidado. | Não incluir outro parser no caminho principal sem benchmark comparativo de fidelidade, coordenadas e limites; medir fluxo atual primeiro. |
| [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) e [defusedxml](https://github.com/tiran/defusedxml) | Extensão ou MIME sozinhos não bastam; expansão de ZIP e XML são superfícies de risco. | Allowlist ZIP/OOXML, limites, XML sem DTD/entidades/rede, sem extração; upload remoto continua bloqueado. |
| [SpreadsheetBench (NeurIPS 2024)](https://proceedings.neurips.cc/paper_files/paper/2024/hash/ac840df270ac537dd74530a15c332684-Abstract-Datasets_and_Benchmarks_Track.html) | Tarefas de planilhas realistas envolvem layouts e operações muito mais diversos que exemplos mínimos. | Diversificar corpus antes do piloto; não usar os exemplos sintéticos como estimativa de acurácia em empresas. IA não interpreta nem calcula no Dia 2. |
| Zhu et al., [SpreadsheetBench 2 (preprint, junho de 2026)](https://arxiv.org/abs/2606.29955) | Em fluxos de trabalho completos, inspeção insuficiente e seleção incorreta de células são problemas significativos dos agentes avaliados. | Exigir região e cabeçalho confirmados, manter coordenadas e separar sugestões de decisões. É evidência sobre agentes, não avaliação do Confere. |
| [Python Decimal](https://docs.python.org/3.12/library/decimal.html) | Aritmética decimal tem representação exata de números decimais e contexto explícito para operações. | Locale confirmado, limites contratuais, sem float no caminho numérico; cálculo de diferenças e tolerâncias fica para o motor. |

## Alternativas consideradas

- **csv + openpyxl read_only:** simples e madura; a API de células oferece tipos
  já convertidos. Seria suficiente para muitas planilhas, mas não permite
  verificar diretamente o lexema numérico; foi substituída pelo leitor restrito
  que reaproveita apenas helpers de formato do openpyxl.
- **Leitor OOXML próprio (escolhido para este recorte):** melhora a explicitação de
  origens, valores e regras de rejeição; aumenta a responsabilidade por manutenção
  e testes de compatibilidade. Não tenta reimplementar Excel, renderização ou
  toda a especificação. A necessidade de restrição deve ser revisitada quando
  existirem amostras autorizadas.
- **Pandas/Polars/Calamine:** úteis para análise tabular e dados homogêneos.
  Não são a fronteira de ingestão escolhida porque tipos inferidos, regiões
  recortadas ou conversão de números precisam ser controlados. Podem ser avaliados
  após a fronteira validada, sem substituir evidência.
- **CleverCSV/IA:** apenas candidatas para ajudar o operador a confirmar layouts.
  Não introduzir uma dependência nem inferir encoding, coluna, localidade ou
  tipo sem necessidade validada.

## Limites da evidência

Não foi realizado benchmark comparativo de bibliotecas alternativas, estudo com
usuários, auditoria profissional ou avaliação de documentos de empresa. A
medição sintética exercita apenas três colunas e fórmulas simples nos testes;
não prova suporte geral ao Excel. O código rejeita deliberadamente muitos
arquivos válidos fora do subconjunto. As fontes mais antigas permanecem porque
descrevem o formato, algoritmos ou comportamentos estáveis, não por serem novidades.
