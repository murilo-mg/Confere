# Confere

Assistente administrativo para consolidar planilhas e documentos, calcular valores e identificar divergências com origem verificável.

## Ideia

O Confere ajuda uma pessoa a conferir arquivos recorrentes, como uma relação de pedidos e uma relação de notas ou pagamentos. Ele organiza colunas diferentes, aplica regras de comparação, separa divergências e mostra de onde veio cada valor. O usuário revisa os casos incertos antes de exportar o resultado.

**Estado:** pesquisa e planejamento. Ainda não há aplicação implementada.

## Primeiro recorte

Uma conferência entre duas ou mais planilhas `.xlsx`/`.csv` com registros de uma mesma operação. A pessoa escolhe as colunas que representam identificador, data e valor; o Confere compara os registros, calcula diferenças e entrega uma planilha de resultados com referências a arquivo, aba, linha e célula de origem.

## Documentação

- [Plano do produto e da engenharia](docs/PLANO.md): fluxo, arquitetura, IA, treinamento, segurança, avaliação e marcos.
- [Pesquisa e referências](docs/PESQUISA.md): artigos, livros, produtos existentes, tendências e implicações para o projeto.
- [Decisões e questões de descoberta](docs/DECISOES.md): hipóteses, escolhas iniciais e perguntas para o piloto.

## Princípios

1. Um valor calculado deve ter regra e origem verificáveis.
2. Registros ambíguos ficam pendentes de revisão; não se transformam em correspondências automáticas.
3. A IA ajuda a entender a intenção e o formato das planilhas. Cálculos e comparações passam por um motor determinístico.
4. Os arquivos originais não são alterados.
5. A primeira versão funciona localmente e não exige enviar planilhas a um serviço externo.

Pesquisa revisada em 17 de dezembro de 2026.
