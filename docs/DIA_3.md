# Dia 3 — conferência determinística local (27/12/2026)

Base: commit `b6bc9cf` (Dia 2 publicado). O plano preliminar de 22/12 foi
transformado em implementação. Esta entrega não implanta o serviço nem abre upload.

## Entrega

- Chaves compostas por tuplas, normalização conforme perfil e separação de
  chaves inválidas; índice por chave sem produto cartesiano.
- Classificação, comparação textual, decimal e de data com regras tipadas.
  Duplicata em qualquer lado permanece pendente; pares únicos avaliam todas
  as regras, inclusive quando outra regra falhar. Estado inválido precede
  divergência em pares.
- Manifesto v1 com fonte, hash, perfil, versão, contagens independentes, chave,
  referências de registros/células e verificações. JSON serializado sob
  orçamento e validado integralmente antes de qualquer publicação.
- CLI `compare` e resumo agregado; totais decimais e JSON somente por opção
  explícita. Nenhum dado real foi usado.
- Gabaritos existentes preservados; regressões, testes baseados em propriedades,
  comparação com oráculo de varredura e ensaio sintético de desempenho.

## Regra de decisão

| Chave | Cardinalidade A:B | Resultado |
|---|---|---|
| Inválida/ausente | registro isolado | invalid |
| Válida e repetida | 2:0, 0:2, 1:n, n:1, n:m | duplicate |
| Válida, única | 1:0 | only_left |
| Válida, única | 0:1 | only_right |
| Válida, única | 1:1 + campo pendente | invalid |
| Válida, única | 1:1 + campo fora da tolerância | divergent |
| Válida, única | 1:1 + todas as regras satisfeitas | matched |

Tolerâncias absolutas inclusivas, diferença B−A. Decimal local com precisão 40
e traps de arredondamento/inexatidão; datas por diferença inteira em dias.
Zero negativo em diferenças/totais recebe sinal positivo sem perder escala.
Valores canônicos mantêm a escala original da normalização. Não cruzar regras,
moedas ou unidades, e não gerar diferença a partir de fórmula.

## Limites e próximos passos

O motor é local e deliberadamente limitado a 20 mil linhas somadas,
100 mil valores mapeados e 16 MiB de manifesto, além dos tetos do Dia 2.
Esses números não equivalem a uma garantia de capacidade em produção.
Gabaritos e testes comprovam o comportamento no corpus sintético, não
acurácia em arquivos de uma empresa ainda não observados.
Planejamento para Dia 4 em [DIA_4.md](DIA_4.md), resultados e limitações da
validação em [REVISAO_DIA_3.md](REVISAO_DIA_3.md).
