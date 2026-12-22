# Revisão técnica do Dia 2 — 22/12/2026

Base publicada: `f5375dd03c13df4467e7e27ecb7767c5d9589cc2` (Dia 1);
revisão da primeira entrega local do Dia 2, ainda sem push. A prioridade é
evitar resultados silenciosamente incorretos e reduzir riscos do parser antes
da primeira comparação. Não há teste com documentos reais de empresa.

## Achados e correções

| Achado na primeira entrega | Risco | Correção e regressão |
|---|---|---|
| Decimal nativo com formato de escala ou unidade, como `0.0,,"M"` ou moeda | Comparar o número armazenado com um número textual de outra unidade, sem aviso | Somente formatos numéricos simples, sem unidade/fator de escala, são normalizados. Moeda, fração, unidade, percentagem e formatos não reconhecidos ficam pendentes; o bruto permanece. Não arredondar pelo formato de exibição. |
| Formato numérico de data condicional ou diferencial | Confundir um número com uma data dependendo do ramo de formatação | Data condicional/multisseção fica inválida; rejeitar estilos diferenciais com numFmt, sem avaliar fórmulas de formatação. |
| Linha/coluna oculta na seleção ou filtro ativo | Comparar registros que o operador não viu | Inspeção informa ocultação/filtro; bloquear preparação da região atingida. Filtro ativo ou ocultação padrão bloqueiam aba, não executar filtros. Regiões visíveis fora de faixas ocultas continuam utilizáveis. |
| Texto XLSX com tipo `str` sem fórmula | Resultado de fórmula sem evidência da expressão pode parecer chave textual normal | Marcar conteúdo não vazio como erro de origem; não usar cache como entrada confirmada. |
| Quebras de linha, caracteres de controle/formatos invisíveis dentro de chave | Diferenças imperceptíveis, identificadores difíceis de revisar | Preservar bruto, sinalizar chave pendente; não apagar caracteres nem fazer normalização Unicode implícita. Texto descritivo ainda pode conter multilinha. |
| Referências repetidas a string compartilhada longa | Poucos bytes no ZIP podem gerar muito trabalho lógico e consumo posterior de memória | Orçamento de 16 milhões de caracteres decodificados por arquivo (inclui valor/lexema/formato repetidos; CSV também aplica limite). |
| Muitas regras reutilizando uma coluna | Orçamento de células não limita normalizações repetidas | Até 1 milhão de valores mapeados e 32 milhões de caracteres de dados mapeados somados nas duas regiões, contando cada regra. Validação antes de normalizar a linha; sem sucesso parcial. Região é iterável uma única vez. |
| ZipFile monta ZipInfo antes do limite de número de partes | Alocação desnecessária de muitos objetos para um arquivo rejeitado | Verificar diretório central ZIP32, contagem declarada/observada e limites antes de criar ZipFile. Depois manter validação de partes, relações, XML, tamanho e CRC. Não é validação forense do fluxo DEFLATE (ZipExtFile pode limitar pelo tamanho declarado); isolamento e timeout continuam necessários. |
| Perfil JSON era aberto pelo método comum | FIFO pode bloquear antes dos controles da planilha | Compartilhar leitura local de arquivo regular entre JSON e fontes, com limites e verificação de alterações; testar FIFO e symlink final. |
| XLSX simples regravado no Calc recusado | Compatibilidade prática menor que esperada | Aceitar três declarações MIME inertes do Calc quando não houver partes de imagem/fonte (partes continuam proibidas). Comparar código de estilo General, não apenas ID zero. Testes sintéticos e ensaio com Calc instalado. |

As políticas são deliberadamente conservadoras, não implementação completa de
Excel, UTS #39 ou de OOXML. A recusa de formatos contábeis/moeda é uma
restrição material: usar valores numéricos em unidade conhecida e formato
simples em uma cópia autorizada, sem alterar o arquivo original. Futuramente
adicionar unidade/moeda explicitamente configurada no perfil, com aprovação
do operador e testes próprios. Não inferir unidade pelo símbolo ou locale.

## Pesquisa complementar

| Fonte | Consequência concreta |
|---|---|
| Microsoft, [Customize a number format](https://support.microsoft.com/en-us/excel/review-guidelines-for-customizing-a-number-format) e [format cells](https://learn.microsoft.com/en-us/office/troubleshoot/excel/format-cells-settings) | Vírgula pode agrupar ou escalar; formatos têm seções condicionais e podem ocultar o valor. Justifica lista positiva de formatos numéricos. |
| [Open XML CellValue](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.spreadsheet.cellvalue), [discussão de ST_CellType em Stack Overflow](https://stackoverflow.com/questions/4740179/whats-the-difference-between-c-t-str-and-cis-in-office-open-xml) | Tipo de string e cache de fórmula precisam de interpretação distinta; fórum como pista, documentação de formato como referência principal. |
| Microsoft [AutoFilter](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.spreadsheet.autofilter) e [Row.Hidden](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.spreadsheet.row.hidden); [auditoria de planilhas, ICAEW 2024](https://www.icaew.com/technical/audit-and-assurance/faculty-resources/audit-and-beyond/2024/articles/the-auditors-review-of-management-spreadsheets) | Identificar linhas/colunas/abas ocultas antes de reconciliar. Não confundir inspeção física com visual. |
| [UTS #39, revisão 34 (2026)](https://www.unicode.org/reports/tr39/tr39-34.html) | Dificuldade humana de reconhecer identificadores visualmente semelhantes. Adotar checagem limitada de controles/formatos invisíveis, sem alegar detecção completa de confusáveis. |
| [Frictionless Table Schema](https://specs.frictionlessdata.io/table-schema/) e [frictionless-py — validação](https://github.com/frictionlessdata/frictionless-py/blob/main/docs/guides/validating-data.md) | Manter esquema e relatórios de qualidade explícitos; valores ausentes não devem ser adivinhados. Não importar framework pesado nesta fase; avaliar regras adicionais como sugestões. |
| Chen et al., [Auto-Test, SIGMOD 2025](https://www.microsoft.com/en-us/research/publication/auto-test-learning-semantic-domain-constraints-for-unsupervised-error-detection-in-tables/) | Pesquisa sobre restrições semânticas inferidas a partir de tabelas. Possível inspiração para sugestões de regras com avaliação; não substituir o perfil confirmado do piloto nem declarar precisão do Confere. |
| [SEC-FinTables, Findings of ACL 2026](https://aclanthology.org/2026.findings-acl.764/) | Avalia detecção de inconsistências lógicas de tabelas financeiras por LLM. Inspirar testes de totais/componentes no futuro, mantendo aritmética determinística e casos sintéticos independentes. |
| [CVE-2024-0450](https://www.cve.org/CVERecord?id=2024-0450) e [Python issue 36260](https://bugs.python.org/issue36260) | Bibliotecas ZIP também têm limitações e histórico de DoS. Manter Python atualizado, verificação precoce e limites; não expor parser sozinho como serviço. |
| [python-calamine](https://github.com/dimastbk/python-calamine/blob/master/README.md) | O recorte de área vazia padrão exige opção/validação para preservar coordenadas. Ainda não fizemos benchmark comparativo; não trocar parser por desempenho presumido. |

## Interoperabilidade

Ensaio opcional reproduzível:

```bash
uv run --locked --all-groups python -m scripts.check_libreoffice
```

Cria arquivo sintético em diretório temporário, regrava localmente com
`soffice --headless` e perfil isolado, lê ambas fontes e compara resultados
canônicos de identificador, número e data. Não instala LibreOffice como
dependência de produção, não usa arquivos fornecidos por terceiros. A versão
encontrada neste ambiente é de desenvolvimento (LibreOfficeDev
26.8.0.0.alpha0); não equivale a validação de versões estáveis do Excel/Calc.
Testes unitários reproduzem as duas diferenças de pacote/estilo observadas.

## Verificações da revisão

| Verificação local | Resultado |
|---|---|
| Python 3.12.16 | 204 testes aprovados; cobertura conjunta 86,85% |
| Python 3.13.5 | 204 testes aprovados; cobertura conjunta 86,85% |
| Ruff lint e formato | 27 arquivos Python, aprovados |
| Lockfile | consistente |
| uv audit --locked | 33 pacotes; sem vulnerabilidades conhecidas ou status adversos na consulta |
| Smoke CLI | pedidos/notas CSV e estoque XLSX aprovados |
| Ensaio opcional Calc | chave 000123, valor 123.45 e data 2026-12-22 preservados |

São 34 testes a mais que na primeira entrega do Dia 2, 127 a mais que no Dia 1.
Alterado um teste anterior: cadeia multilinha continua preservada na célula
bruta/linhas físicas, mas deixa de ser chave válida. Nenhum teste foi removido.

## Desempenho da revisão

Mesma metodologia do relatório inicial (uma execução por configuração;
RSS inclui geração, tempo apenas preparação). Resultados não são um SLO.

| Formato | Linhas por fonte | Células selecionadas somadas | Bytes dos arquivos | Tempo (s) | RSS pico (MiB) |
|---|---:|---:|---:|---:|---:|
| CSV | 1000 | 6000 | 50059 | 0.067 | 34.5 |
| CSV | 10000 | 60000 | 500059 | 0.687 | 36.5 |
| CSV | 50000 | 300000 | 2500059 | 3.224 | 45.1 |
| XLSX | 1000 | 6000 | 37854 | 0.255 | 36.5 |
| XLSX | 10000 | 60000 | 279380 | 2.178 | 36.7 |
| XLSX | 50000 | 300000 | 1350090 | 11.377 | 38.5 |

A 50 mil linhas por fonte, a primeira entrega registrou 3,032 s CSV e
10,771 s XLSX. A revisão acrescentou aproximadamente 6% de tempo nessa
medida pontual, com pico de memória semelhante. Não é comparação estatística.

## Portas para o Dia 3

- Usar as regiões em passagem única e não publicar/confirmar resultado antes
  da saída bem-sucedida de open_pair. Manter contagem explícita de cada
  categoria; não parear chave ausente ou duplicada por ordem de entrada.
- Indexar o mínimo necessário (chave, referência, campos mapeados), evitar
  guardar todas as células brutas em memória no motor. Revalidar manifesto e
  provar conservação de registros; medir pico em região larga e muitos grupos.
- Testar unidades, limites decimais, fórmulas pendentes, colisões de chaves após
  trim/casefold, ordenação determinística, permutações e fonte modificada.
- Introduzir sugestões por IA apenas depois de uma avaliação de qualidade e
  sem envio de documentos reais a terceiros. No piloto, confirmação humana.
- Upload remoto permanece bloqueado até autenticação, autorização, isolamento
  de worker sem rede, timeout/quotas, retenção, testes de segurança e autorização
  para amostras reais. Não confundir cobertura ou auditoria com segurança pronta.
