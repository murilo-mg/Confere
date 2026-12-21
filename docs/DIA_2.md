# Dia 2 — plano preliminar de ingestão segura e normalização

Objetivo: transformar dois arquivos sintéticos em regiões inspecionáveis, com
origem, tipo e estado preservados. O motor de comparação vem depois. Este
documento é planejamento, não relatório de implementação.

## Fluxo pretendido

1. Receber um caminho local autorizado, limitar tamanho, calcular SHA-256 dos
   bytes e identificar CSV/XLSX pelo conteúdo. Não alterar arquivo.
2. Listar abas e candidatos a regiões, mostrar prévia limitada com coordenadas.
   CSV exige encoding e separador; sugestão nunca equivale a confirmação.
3. Confirmar layout: aba ou dialeto, cabeçalho, intervalo e colunas esperadas.
   Validar orçamento de linhas, colunas e células somadas das duas fontes.
4. Decodificar em RawCell (texto, número, tipo de data, vazio, erro, fórmula,
   outros tipos definidos), sem inventar informação; guardar referência.
5. Normalizar conforme cada perfil; produzir CellValue canônica ou razão
   explícita de pendência. Contabilizar inclusive linhas vazias selecionadas.
6. Mostrar resumo local (linhas válidas, inválidas, avisos, coordenadas);
   verificar hash do original ao final. Não inferir conciliação ou exportar ainda.

## Ferramentas candidatas

| Problema | Decisão preliminar |
|---|---|
| CSV irregular | csv da biblioteca padrão, newline="", strict=True, decodificação estrita UTF-8/UTF-8-SIG/CP1252, delimitador confirmado, aspas padrão; CleverCSV é candidato só para sugestões futuras |
| XLSX | openpyxl em read_only, data_only=False, keep_links=False, com defusedxml; verificar ZIP/OOXML e metadados antes do parser |
| Precisão | Decimal e date da biblioteca padrão; locale e formato por fonte; não converter ID para número ou remover zeros |
| Testes | pytest, Hypothesis, pytest-cov; XlsxWriter para fixtures reproduzíveis e ZIP sintético para testes hostis, sem dados pessoais |
| Desempenho | Medir tempo e pico de memória em amostras crescentes; avaliar python-calamine apenas se os números justificarem e preservar coordenadas/tipos |

CSV precisa preservar número lógico e intervalo físico inclusive quando há
quebra dentro de aspas. Linha de largura irregular deve resultar em erro com
coordenada, não ser truncada/preenchida em silêncio. Cabeçalhos iguais são
desambiguados pelo índice confirmado, cabeçalho vazio ou modificado bloqueia
reutilização automática. Campo com zeros iniciais continua string.

XLSX é ZIP: limitar entrada, partes e bytes descomprimidos declarados **e
efetivamente lidos**, rejeitar nomes inseguros, duplicações, arquivo criptografado,
macros, relações externas e formatos não suportados; usar parser XML protegido
e orçamento também na inspeção de dimensões, shared strings e estilos. Não
confiar em max_row/max_column declarados nem fazer materialização de região
ilimitada. Fechar workbook. Sem execução de Office, fórmulas, links ou macros.
Cache de fórmula nunca é valor confirmado. Datas 1900/1904, células mescladas,
número formatado como identificador e data versus duração exigem política
explícita/teste. Se a informação não puder ser recuperada com fidelidade,
marcar não suportado — não tentar adivinhar.

## Critérios de aceite e limites

- Dois casos sintéticos passam em CSV e XLSX e referências apontam para célula correta.
- CSV com BOM, CP1252, multilinha, aspas inválidas, variação de largura, blanks;
  XLSX com cabeçalho deslocado, fórmula/cache, erro, data/época, dimensão suspeita
  e valor longo; arquivos truncados ou hostis falham de forma controlada.
- Normalização brasileira/internacional: 1.234,56 e 1,234.56 sob regras explícitas;
  datas impossíveis, texto com zeros, tipos inesperados, tolerância de escala.
- Contagem de entrada independente da saída e hashes originais idênticos.
- Testes de recursos e rejeição por limites; sem benchmark definitivo até medir.
- Nenhum upload remoto, login artesanal, IA, OCR ou alteração das fontes.
  Política de segurança continua bloqueando o piloto. Antes de usar documentos
  reais, conferir autorização e exemplos anonimizados com o usuário piloto.

As referências e razões estão em [REVISAO_DIA_1.md](REVISAO_DIA_1.md).
