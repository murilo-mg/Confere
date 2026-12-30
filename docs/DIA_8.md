# Dia 8 — Excel e LibreOffice no piloto web

A edição web agora permite delimitar uma tabela em cada arquivo. O motor
Python e o aplicativo Linux continuam na versão 0.2.0.

## Conferir uma tabela com título e total

Imagine que o título ocupe A1 até E1, a linha 2 tenha os nomes das colunas,
as linhas 3 até 102 contenham os pedidos e a linha 103 some os valores.

1. Escolha a aba de dados. Havendo mais de uma aba visível, selecione uma delas.
2. Preencha **Linha do cabeçalho** com 2 e **Última linha** com 102.
   A última linha entra na comparação. Em branco, o campo inclui o fim do arquivo.
3. Verifique os títulos, a contagem e o aviso de linhas excluídas.
   O exemplo deve mostrar 100 registros se todas as linhas estiverem preenchidas.
4. Defina as regras, revise as fontes e confira. O relatório identifica
   o arquivo, a aba, o intervalo e a linha original de cada registro incluído.

No CSV, os números contam registros lógicos, inclusive os que têm quebras de
linha entre aspas. Se aparecer um erro de codificação num arquivo antigo,
teste Windows-1252 e confira os acentos. O separador inicial considera os
delimitadores fora de aspas no primeiro registro. Corrija-o manualmente
quando houver um título antes do cabeçalho.

## Regras de comparação

| Dado | Como configurar | Cuidado |
| --- | --- | --- |
| Código textual 001 | Chave, dígitos em branco | O texto 1 continua diferente do texto 001. |
| Número 1 no XLSX e texto 001 na outra fonte | Chave com 3 dígitos | Use apenas quando o padrão de três posições for conhecido. Confira duplicidades após preencher zeros. |
| Quantidade ou preço | Número com tolerância adequada | Até seis casas decimais na comparação. O leitor expande expoentes do XLSX sem arredondar. |
| Data | Data | Seriais de dias inteiros e datas civis em ISO ou DD/MM/AAAA. Horários exigem tratamento separado. |

A largura só se aplica a números de células XLSX. O Confere mantém o valor
original nas colunas de evidência da chave e o código ajustado na coluna
de agrupamento. Frações, negativos e números maiores que a largura indicada
ficam inválidos. Nenhuma regra recupera precisão já perdida na planilha.

As fórmulas não são executadas. Dentro da região conferida, uma fórmula,
mesclagem, linha oculta, link ou célula com erro impede o avanço. Corrija
a origem ou crie uma cópia só com os valores conferidos. Não exclua registros
de trabalho apenas para remover um aviso. Desative filtros ativos e reexiba
as colunas ocultas da aba. A compatibilidade se limita a XLSX e CSV.
Arquivos XLS, ODS e XLSM precisam ser convertidos antes do uso.

## Verificação e fontes

Os testes em [WEB.md](WEB.md) incluem o fluxo HTTPS em Chromium, os gabaritos,
seleção de abas, tabelas estruturadas com e sem filtro ativo, títulos,
rodapés, zeros à esquerda, datas e leitura do relatório baixado. Para testar
o motor local com o LibreOffice instalado, execute também
`uv run --locked --all-groups python -m scripts.check_libreoffice`.

- [Microsoft — sistemas de data](https://support.microsoft.com/pt-br/excel/date-systems-in-excel). A diferença de 1.462 dias requer considerar a época de cada arquivo.
- [openpyxl — datas em XLSX](https://openpyxl.readthedocs.io/en/stable/datetime.html). Testes cobrem datas ISO e seriais, inclusive a exceção de fevereiro de 1900.
- [Microsoft — fórmulas em SpreadsheetML](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-formulas). O resultado armazenado pode refletir o último cálculo ou estar ausente.
- [LibreOffice — filtros de conversão](https://help.libreoffice.org/latest/en-US/text/shared/guide/convertfilters.html). Foram ensaiados os filtros Calc MS Excel 2007 XML e Calc Office Open XML com dados fictícios.
