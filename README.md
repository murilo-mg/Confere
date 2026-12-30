# Confere

Assistente administrativo para consolidar planilhas e documentos, calcular valores e identificar divergências com origem verificável.

## Piloto web privado

Abra o endereço recebido do operador e use o seu código individual. Escolha
**Pedidos e notas** ou **Estoque**, revise as regras e abra os resultados.
A comparação de CSV e XLSX acontece na aba, sem upload de planilhas.
Baixe o XLSX antes de sair. O piloto usa dados fictícios e não mantém histórico.
Consulte [acesso, limites e testes](docs/WEB.md) e o [guia do Dia 8](docs/DIA_8.md)
para escolher intervalos, importar CSV e comparar datas e códigos no navegador.

## Primeira conferência local

Na raiz do projeto, em Linux com uv, use o exemplo de pedidos.

```bash
uv run --locked python -m confere iniciar --demo pedidos_notas
```

Abra o endereço completo do terminal no mesmo computador. Valide as fontes,
confira as colunas usadas, confirme as regras e execute. Abra a revisão e
procure a chave `002`. O valor cobrado supera o previsto em 25,00.
Registre uma decisão, exporte o XLSX e encerre com Ctrl+C.

Para escolher arquivos, usar outro perfil ou reabrir uma sessão salva, execute
`uv run --locked python -m confere iniciar` em ambiente gráfico com Tk.
O [manual](docs/MANUAL.md) traz o segundo exemplo e a verificação local.

## Ideia

O Confere ajuda uma pessoa a conferir arquivos recorrentes, como uma relação de pedidos e uma relação de notas ou pagamentos. Ele organiza colunas diferentes, aplica regras de comparação, separa divergências e mostra de onde veio cada valor. O usuário revisa os casos incertos antes de exportar o resultado.

A versão local 0.2.0 inclui o motor Python, o manifesto verificável e a
opção de reter uma execução. A edição web implementa um subconjunto
independente das regras para testes em navegador. As duas edições usam os
mesmos exemplos e gabaritos. O uso na rotina real ainda precisa ser validado.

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
A aplicação web não expõe essa API nem recebe os arquivos no servidor.

## Bancada local de conferência (Dias 5 e 6)

```bash
uv run --locked python -m confere workbench \
  --profile examples/pedidos_notas/profile.json \
  --left examples/pedidos_notas/pedidos.csv \
  --right examples/pedidos_notas/notas.csv
```

Abra o endereço com token do terminal. Valide fontes e regras, confirme,
execute e revise. Não há upload de arquivos no browser. Por padrão a execução
é temporária; `--keep` conserva um resultado local validado, elegível para
limpeza após 24h na próxima abertura de workbench/runs.
`python -m confere runs` lista IDs; `workbench --resume ID` reabre e
`runs --delete ID` exclui uma execução gerenciada. Use os comandos com uv.
**Somente Linux/local; não exponha à rede.** Consulte o
[Dia 5](docs/DIA_5.md), [Dia 6](docs/DIA_6.md) e
[evidências](docs/REVISAO_DIAS_5_6.md). Veja também o [fechamento do Dia 7](docs/DIA_7.md).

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
pelos comandos `review` e `workbench`, com bind loopback. Ctrl+C encerra a sessão.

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
- [Dia 5 — bancada local](docs/DIA_5.md)
- [Dia 6 — operação e recuperação](docs/DIA_6.md)
- [Dia 7 — entrega, pesquisa e roteiro de aceite](docs/DIA_7.md)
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
3. A IA é uma hipótese futura para sugerir mapeamentos. Cálculos e comparações passam por um motor determinístico.
4. Os arquivos originais não são alterados.
5. A primeira versão usa dados sintéticos ou anonimizados até as regras de privacidade e o ambiente de uso estarem claros.

Pesquisa inicial de 17/12/2026; revisão técnica em 21/12/2026; ingestão local em 22/12/2026; motor local em 27/12/2026.
