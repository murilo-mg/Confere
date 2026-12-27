# Confere

Assistente administrativo para consolidar planilhas e documentos, calcular valores e identificar divergências com origem verificável.

## Ideia

O Confere ajuda uma pessoa a conferir arquivos recorrentes, como uma relação de pedidos e uma relação de notas ou pagamentos. Ele organiza colunas diferentes, aplica regras de comparação, separa divergências e mostra de onde veio cada valor. O usuário revisa os casos incertos antes de exportar o resultado.

**Estado:** desenvolvimento inicial (0.1.0). Fundação, ingestão tabular CSV/XLSX e motor local de comparação 1:1
com valores exatos e manifesto verificável. Interface local de revisão e exportação XLSX já disponíveis. Upload, interface
remota e piloto privado pela internet ainda não estão implementados.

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

## Inspecionar e preparar

```bash
uv run --locked python -m confere inspect examples/pedidos_notas/pedidos.csv --encoding utf-8 --delimiter semicolon
uv run --locked python -m confere prepare examples/pedidos_notas/profile.json --left examples/pedidos_notas/pedidos.csv --right examples/pedidos_notas/notas.csv
```

A prévia omite valores por padrão; `--show-values` os exibe localmente.
`prepare` verifica e normaliza as duas regiões, mas ainda não compara registros.
XLSX tem suporte tabular restrito, não compatibilidade geral com Excel.
A revisão recusa linhas/colunas ocultas selecionadas, filtros ativos e
formatos numéricos de unidade ambígua; consulte a documentação.
Consulte o [manual](docs/MANUAL.md) para exemplos XLSX, limites e erros.

## Conferir duas fontes localmente

```bash
install -d -m 700 data
uv run --locked python -m confere compare examples/pedidos_notas/profile.json \
  --left examples/pedidos_notas/pedidos.csv --right examples/pedidos_notas/notas.csv \
  --manifest data/pedidos-resultado.manifest.json --show-totals
uv run --locked python -m confere validate manifest data/pedidos-resultado.manifest.json
```

Sem `--manifest`, apenas resumo de contagens; `--show-totals` é opcional e
revela totais dos pares integralmente válidos por regra decimal. Os seis estados
incluem duplicidades e pendências, nunca aprovadas automaticamente. A saída
JSON contém dados sensíveis: grave em diretório privado existente, fora do Git.
O motor tem teto próprio de 20 mil registros **somados**, 100 mil
valores mapeados e 16 MiB de manifesto. A escrita não substitui outro arquivo.
Ainda não existe interface de upload ou conferência pela internet.

## Abrir a interface local de revisão (Dia 4)

```bash
uv run --locked python -m confere review --demo
```

Abra **o endereço completo mostrado no terminal** (inclui token de sessão).
A demonstração usa dados fictícios; decisões ficam em memória por padrão.
Para revisar um manifesto gerado pelo motor e conservar decisões localmente:

```bash
install -d -m 700 data
uv run --locked python -m confere review --manifest data/pedidos-resultado.manifest.json \
  --db data/reviews.sqlite
```

A interface oferece distribuição de estados, filtros, busca, paginação, painel
de evidências, decisões com histórico e exportação XLSX. O banco guarda
eventos separados da classificação original, vinculados ao hash exato do
manifesto. Não há autenticação multiusuário ou upload. **Não exponha o
servidor, o token ou o diretório de dados à rede.** A UI de revisão é servida
somente pelo comando `review`, com bind loopback. Ctrl+C encerra a sessão.

## Documentação

- [Dia 1: fundação e decisões](docs/DIA_1.md)
- [Dia 1: revisão, fontes e testes](docs/REVISAO_DIA_1.md)
- [Dia 2: ingestão, validação e medidas iniciais](docs/DIA_2.md)
- [Dia 2: revisão técnica, interoperabilidade e novos testes](docs/REVISAO_DIA_2.md)
- [Pesquisa aplicada do Dia 2](docs/PESQUISA_DIA_2.md)
- [Dia 3: motor determinístico local](docs/DIA_3.md)
- [Pesquisa e decisões do Dia 3](docs/PESQUISA_DIA_3.md)
- [Revisão, testes e desempenho do Dia 3](docs/REVISAO_DIA_3.md)
- [Dia 4: interface de revisão, histórico e exportação](docs/DIA_4.md)
- [Pesquisa de interface e segurança do Dia 4](docs/PESQUISA_DIA_4.md)
- [Revisão do Dia 4](docs/REVISAO_DIA_4.md)
- [Dia 5: plano preliminar](docs/DIA_5.md)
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

Pesquisa inicial de 17/12/2026; revisão técnica em 21/12/2026; ingestão local em 22/12/2026; motor local em 27/12/2026.
