# Pesquisa aplicada e decisões — Dia 3 (27/12/2026)

Escopo: reconciliação tabular exata com perfil confirmado. Reavaliadas as
referências da preparação de 22/12 e documentação atual. O objetivo não é
automatizar associação probabilística sem avaliação de domínio.

| Referência consultada | Aplicação concreta |
|---|---|
| Binette & Steorts (2022), [Almost all of entity resolution](https://pmc.ncbi.nlm.nih.gov/articles/PMC11636688/), Science Advances, doi:10.1126/sciadv.abi8021 | Distinguir correspondência determinística de resolução probabilística; igualdade de chave é regra operacional, não probabilidade de identidade real. |
| [pandas merge](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.merge.html) e [guia de junções](https://pandas.pydata.org/docs/user_guide/merging.html) | Duplicatas ampliam junções e chaves nulas podem ser pareadas. Classificar cardinalidade primeiro e isolar pendências; não usar merge irrestrito. |
| [Stack Overflow: outer join com chaves duplicadas](https://stackoverflow.com/questions/57031416/pandas-merge-outer-join-with-duplicate-keys-on-both-sides-results-in-cartesian) | Caso concreto do problema do produto cartesiano. Pareamento por índice de ocorrência ou posição, sugerido no fórum, foi rejeitado: não garante correspondência administrativa sob permutação. |
| [DataComPy, repositório](https://github.com/capitalone/datacompy) e [referência de API](https://capitalone.github.io/datacompy/api/datacompy.html) | Inspirar contagens por tipo e regras explícitas. Sem dependência: sua parametrização de tolerância e junção não equivale automaticamente ao contrato decimal e às evidências do Confere. |
| [DuckDB, numeric types](https://duckdb.org/docs/current/sql/data_types/numeric) | Potencial motor futuro para escala e persistência; tipos DECIMAL exatos em +/−, divisão usa ponto flutuante. Definir tipos e medir antes de migrar. |
| [Python Decimal](https://docs.python.org/3.12/library/decimal.html) | Contexto local, traps e precisão suficiente: até 24 dígitos por célula, diferença até 25 e total em até 10 mil pares exige até 29 dígitos. Não arredondar implicitamente. |
| [W3C PROV-DM](https://www.w3.org/TR/prov-dm/) | Fontes e perfil de execução identificam entradas; atividade gera resultados derivados. Inspiração conceitual, não conformidade formal. |
| [Hypothesis](https://hypothesis.readthedocs.io/en/latest/) | Oráculo por busca simples em listas pequenas, permutação, troca de lados, conservação; geração de casos minimizáveis. |
| [Python os](https://docs.python.org/3.12/library/os.html) | Operações relativas ao descritor do diretório e hard link para publicar nome novo sem substituir. Recusa plataformas sem suporte, diretório compartilhado e symlink final. |

## Mecanismos considerados

- Índice Python por tuplas: escolhido por simplicidade e ausência de novas
  dependências. Não construir todos os pares possíveis.
- Dataframe/SQL: podem ser usados futuramente como oráculo para chaves únicas,
  mas exigem semântica explícita de nulos/duplicatas, tipos e evidências.
- Record linkage aproximado: manter para sugestão de candidatos, nunca
  pareamento automático sem corpus rotulado e revisão. Casos reais 1:n
  exigem regras de agregação autorizadas, distintas do perfil 1:1.
- Saída: manifesto v1 já define invariantes. Gerar bytes sob teto incremental
  por resultado e revalidar com a mesma fronteira de leitura. Medir custo de
  reconstrução da árvore; evitar armazenar RawCell no índice.
- Não adicionar LLM à lógica de cálculo ou de decisão. Aprendizado posterior
  depende de métricas e acesso autorizado a exemplos reais.

## Questões abertas

A conferência por regra não é aprovação contábil, deteção de fraude nem
garantia de identidade. É necessário observar o trabalho real, validar que a
chave e unidades têm o mesmo significado nas duas origens e medir precisão e
tempo contra a conferência manual. O próximo avanço de escala deve estudar
persistência/paginação e isolamento, não simplesmente aumentar os tetos.
