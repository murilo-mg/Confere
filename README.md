# Confere

Assistente administrativo para consolidar planilhas e documentos, calcular valores e identificar divergências com origem verificável.

## Ideia

O Confere ajuda uma pessoa a conferir arquivos recorrentes, como uma relação de pedidos e uma relação de notas ou pagamentos. Ele organiza colunas diferentes, aplica regras de comparação, separa divergências e mostra de onde veio cada valor. O usuário revisa os casos incertos antes de exportar o resultado.

**Estado:** pesquisa e planejamento. Ainda não há aplicação implementada.

## Hipótese de primeiro recorte

Uma conferência recorrente escolhida após observar o trabalho real. `.xlsx`, `.csv`, operação local e compras/notas são opções a validar, não requisitos fechados.

## Documentação

- [Plano do produto e da engenharia](docs/PLANO.md): fluxo, arquitetura, IA, treinamento, segurança, avaliação e marcos.
- [Pesquisa e referências](docs/PESQUISA.md): artigos, livros, produtos existentes, tendências e implicações para o projeto.
- [Decisões revisadas e questões de descoberta](docs/DECISOES.md): hipóteses, limites da pesquisa e perguntas para o piloto.
- [Revisão dos erros que o Confere pode tratar](docs/REVISAO_DECISOES.md): taxonomia dos erros, evidência e limites de detecção.

## Princípios

1. Um valor calculado deve ter regra e origem verificáveis.
2. Registros ambíguos ficam pendentes de revisão; não se transformam em correspondências automáticas.
3. A IA ajuda a entender a intenção e o formato das planilhas. Cálculos e comparações passam por um motor determinístico.
4. Os arquivos originais não são alterados.
5. A primeira versão usa dados sintéticos ou anonimizados até as regras de privacidade e o ambiente de uso estarem claros.

Pesquisa revisada em 17 de dezembro de 2026.
