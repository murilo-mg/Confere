# Confere

Assistente administrativo para consolidar planilhas e documentos, calcular valores e identificar divergências com origem verificável.

## Ideia

O Confere ajuda uma pessoa a conferir arquivos recorrentes, como uma relação de pedidos e uma relação de notas ou pagamentos. Ele organiza colunas diferentes, aplica regras de comparação, separa divergências e mostra de onde veio cada valor. O usuário revisa os casos incertos antes de exportar o resultado.

**Estado:** desenvolvimento inicial (0.1.0). Fundação executável e contratos de dados;
leitura, motor de comparação, interface completa e piloto privado ainda não estão implementados.

## Hipótese de primeiro recorte

Conferências administrativas variadas entre duas fontes, com chaves configuráveis e
regras verificáveis. O objetivo é um piloto privado via internet, condicionado à
autorização e às portas de segurança. Pedidos/notas e estoque são casos sintéticos;
a rotina e os formatos reais ainda serão validados.

## Desenvolvimento

Pré-requisito: [uv](https://docs.astral.sh/uv/getting-started/installation/),
Python 3.12 ou 3.13.

```bash
uv sync --locked --all-groups
uv run --locked --all-groups python -m pytest -q --cov=confere --cov-branch --cov-fail-under=80
uv run --locked --all-groups ruff check confere scripts tests
uv run --locked --all-groups uvicorn confere.main:app --host 127.0.0.1 --port 8000
```

Acesse http://127.0.0.1:8000 para ver o estado atual. Não existe upload nesta versão.

## Exemplos e contratos

```bash
uv run --locked --all-groups python -m confere validate profile examples/pedidos_notas/profile.json
uv run --locked --all-groups python -m confere validate profile examples/estoque/profile.json
uv run --locked --all-groups python -m confere schema manifest
uv run --locked --all-groups python scripts/generate_xlsx_examples.py
```

Os CSV e seus gabaritos são fictícios. Os XLSX são gerados localmente em
`data/examples/` e têm cabeçalho deslocado; não versionar arquivos reais.

## Documentação

- [Dia 1: fundação e decisões](docs/DIA_1.md)
- [Dia 1: revisão, fontes e testes](docs/REVISAO_DIA_1.md)
- [Dia 2: plano preliminar](docs/DIA_2.md)
- [Manual de desenvolvimento](docs/MANUAL.md)
- [Histórico de mudanças](CHANGELOG.md)
- [Pesquisa aplicada do Dia 1](docs/PESQUISA_DIA_1.md)
- [Arquitetura](docs/ARQUITETURA.md)
- [Segurança do piloto](docs/SEGURANCA.md)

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

Pesquisa inicial de 17/12/2026; revisão técnica em 21/12/2026.
