# Dia 7 do Confere — versão 0.2.0 para ensaio local

**29/12/2026.** A entrega técnica usa a base local dos Dias 5 e 6 sobre
`7f808ef`. O ensaio com o operador e a validação no ambiente gráfico continuam
pendentes. O [manual](MANUAL.md) descreve como iniciar e como repetir os testes.

## O que mudou

O novo comando `iniciar` usa Tk sob demanda. A seleção de arquivos acontece
no computador, sem enviar caminhos ao navegador. Dois exemplos ficam disponíveis
por nome e versão. Um JSON escolhido pelo operador passa pelo mesmo contrato
estrito. O histórico mostra criação e horário de limpeza, permite reabrir e
pede confirmação para excluir. Por padrão a execução é temporária.

A prévia separa colunas mapeadas das ignoradas na região escolhida. A bancada
exige uma confirmação extra quando os conteúdos coincidem, inclusive para nomes
diferentes. A API verifica esse consentimento antes de iniciar o subprocesso.
A CLI direta `compare` permanece compatível com automações. Diagnósticos do
processo filho trazem o lado e as posições disponíveis, sem valores de células.
A revisão volta ao grupo após a atualização da tabela, quando ele continua visível.

## Evidências desta revisão

- Base com 281 testes e 88,96% de cobertura. Após a revisão, 305 testes
  passaram em Python 3.12.3 com SQLite 3.45.1 e Python 3.12.16 com SQLite
  3.55.0. Cobertura de linhas e ramos de 86,57% nos dois ambientes, acima de
  80%. A janela Tk tem cobertura parcial. O ambiente proíbe sockets locais.
  Os testes ASGI usaram um adaptador temporário de despertar do asyncio por
  pipe, fora do produto. O processamento e o SQLite usaram processos e arquivos reais.
- Três testes JavaScript com DOM simulado conferiram o bloqueio de cópias,
  o caso normal e o diagnóstico de posição. Ruff, sintaxe JavaScript,
  lock e sincronização offline passaram. As duas preparações da CLI,
  os manifestos de pedidos e estoque e a geração da prévia HTML passaram.
- Dois casos antes falhavam ao aceitar U+FFFE e U+FFFF em notas de revisão.
  Esses caracteres não são representáveis no relatório XML. A API agora
  responde 422 antes da gravação. Os testes verificam que o histórico permanece
  intacto e o XLSX pode ser obtido. Não houve migração de bancos existentes.
- Os testes reabriram quatro execuções, pedidos e estoque em CSV e XLSX.
  Rejeitaram o token anterior e uma gravação concorrente desatualizada,
  leram as sete abas do relatório via openpyxl e compararam as chaves,
  classificações e diferenças com os gabaritos. A nota `=1+1` ficou como texto.
  Os bytes dos originais ficaram iguais. As diferenças foram localizadas por
  grupo e regra, inclusive nas duas regras de estoque.
- O teste direto do Chromium e do servidor foi bloqueado pela restrição de
  sockets. A janela Tk não obteve display e a conversão no LibreOffice falhou
  no ambiente isolado. A auditoria não resolveu o DNS de api.osv.dev.
  Excel, leitor de tela, zoom, Python 3.13 e operador real não foram validados.
  O workflow inclui ensaio Tk com Xvfb e Chromium com leitura do download.
  O CI do commit base passou, mas não cobre as modificações locais.

### Carga sintética

Uma execução por combinação, com uma regra decimal e 10% de divergências.
Tempos em segundos. RSS é o pico de memória residente do processo indicado.
O tempo de comparação inclui validação do resultado. O ensaio não mede o tempo humano.

| Formato | Linhas por fonte | Iguais / divergentes | Preparar | Comparar | Exportar | RSS pai / filho (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| CSV | 1.000 | 900 / 100 | 0,668 | 1,036 | 0,592 | 95,5 / 58,1 |
| XLSX | 1.000 | 900 / 100 | 0,770 | 1,148 | 0,631 | 95,3 / 58,7 |
| CSV | 5.000 | 4.500 / 500 | 0,920 | 2,550 | 2,912 | 268,8 / 145,1 |
| XLSX | 5.000 | 4.500 / 500 | 1,723 | 4,528 | 3,148 | 264,5 / 143,0 |

Reproduza com `uv run --locked --all-groups python -m scripts.benchmark_workbench --format csv --rows 5000`,
variando o formato e a quantidade. Os limites do [Dia 6](DIA_6.md) continuam valendo.

## Pesquisa aplicada e decisões

| Evidência | Como usar no Confere |
|---|---|
| Powell, Baker e Lawson, [An auditing protocol for spreadsheet models](https://mba.tuck.dartmouth.edu/spreadsheet/product_pubs_files/auditing.pdf), Information & Management 45 (2008), 312–320, DOI 10.1016/j.im.2008.03.004 | Adotar um protocolo repetível, com gabarito externo ao motor, classificação por grupo e inspeção da evidência. A pesquisa trata de auditoria de planilhas e não mede a eficácia do Confere. |
| [OpenRefine, prévia de importação](https://openrefine.org/docs/manual/starting/) e [Python, seleção nativa de arquivos](https://docs.python.org/pt-br/3.12/library/dialog.html) | Mostrar aba, linha do cabeçalho, intervalo, delimitador e campos escolhidos. Dar ao operador meios de cancelar e corrigir a escolha antes de processar. |
| [Frictionless, relato de falha ao faltar uma chave](https://github.com/frictionlessdata/frictionless-py/issues/1633) | Usar o relato como caso de teste. Se faltar a coluna esperada, indicar a fonte e a posição de forma compreensível e preservar a entrada. O relato não comprova um defeito atual do Confere. |
| [GOV.UK, avaliação moderada](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing) e [medição de usabilidade](https://www.gov.uk/service-manual/measuring-success/usability-benchmarking-a-website-or-whole-service) | Definir tarefas com resposta verificável. Observar sem dar a solução, medir sucesso, tempo, ajuda e falsa conclusão. Um único operador fornece evidência exploratória. |
| [Playwright, downloads](https://playwright.dev/docs/downloads) e [acessibilidade](https://playwright.dev/docs/accessibility-testing), [W3C, verificação inicial](https://www.w3.org/WAI/test-evaluate/preliminary/) | Ler o arquivo efetivamente baixado antes de fechar o contexto. Combinar automação com teclado, foco, zoom e leitor de tela. |
| [SQLite, transações](https://www.sqlite.org/lang_transaction.html) e [verificação de integridade](https://www.sqlite.org/pragma.html#pragma_integrity_check) | Preservar o erro de falta de espaço e testar retomada com banco incorreto. Validar também a associação lógica da execução, que a verificação física não estabelece. |
| [OWASP, autorização](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) e [arquivos](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) | Para a etapa online exigir identidade e autorização por objeto em cada ação, quotas, armazenamento privado e isolamento. A instalação de teste permanece local. |

## Validação fora do ambiente isolado

Execute o [checkup do manual](MANUAL.md) em Linux. No navegador, confira
também Tab, Shift+Tab, Espaço, Enter e Esc com zoom de 200%. Verifique o
aviso de retenção e o retorno do foco ao grupo. Abra uma cópia do relatório
no Excel e no LibreOffice. Confira identificadores, valores e notas após salvar
e reabrir. Registre separadamente cada resultado e a versão do programa.

## Ensaio moderado com o primeiro operador

Usar cópias fictícias. Se o formato da empresa for necessário, reproduzir
apenas a estrutura autorizada com valores inventados. Não registrar nomes,
células, imagens, tokens ou documentos da empresa no repositório.

**Instrução ao participante.** Confira os arquivos, identifique o que precisa
de investigação, mostre como encontrou a origem de uma diferença e entregue
um relatório a alguém que precise conferir seu trabalho. Encerre e tente
retomar o que decidiu na modalidade com histórico.

**Roteiro do observador.** Demonstrar apenas a navegação inicial. Reservar um
segundo caso para execução sem orientação. Se houver ajuda, marcar onde foi
necessária. Registrar se a pessoa entende o que será apagado e se consegue
localizar a origem pelo grupo ou pelas evidências do relatório.

| Caso | Gabarito reservado ao observador |
|---|---|
| Pedidos e notas, 6 + 7 linhas | 7 grupos. 001 e 007 correspondem. 002 tem diferença B−A de +25,00. 003 aparece só em A, 004 está duplicado em B, 005 só em B e 006 está incompleto. A diferença em 002 vem do registro 3, coluna 2 dos dois CSV. |
| Estoque, 5 + 5 linhas | 6 grupos. 0001/A e 0004/A correspondem. 0001/B tem diferença de quantidade +1. 0002/A tem data +1 dia. 0003/A aparece só em A e 0005/A só em B. Comparar por SKU e depósito, mantendo zeros iniciais. |

Os gabaritos estão em `examples/*/expected.json`. No XLSX gerado pelo projeto,
o cabeçalho fica na linha 3, com dois registros de deslocamento em relação
ao CSV. Conferir pelo identificador e pela coordenada do formato utilizado.

Para medir tempo, repetir tarefas equivalentes com variações independentes dos
dados e alternar a ordem manual/ferramenta. Não comparar diretamente o tempo
do caso de pedidos com o de estoque como se fosse ganho de produtividade.
Registrar em cada sessão o tempo total desde a seleção até a entrega, a
quantidade de intervenções, as divergências encontradas, as falsas aprovações,
os erros na localização e o retrabalho. Se o tempo manual for positivo,
calcular a variação percentual por tarefa como 100 × (manual − Confere) / manual.

| Registro por tarefa | Manual | Confere |
|---|---|---|
| Caso, versão de perfil e forma de uso | | |
| Tempo total em segundos | | |
| Grupos corretos / total do gabarito | | |
| Falsas aprovações e pendências omitidas | | |
| Intervenções e correções necessárias | | |
| Localizou origem, confirmou decisão, entregou XLSX | | |

## Decisão de saída

**Aprovar piloto local com dados de teste** quando os dois gabaritos coincidirem
integralmente, nenhuma duplicidade ou entrada inválida for dada como conferida,
a segunda tarefa terminar sem assistência, a origem for localizável em até
dois cliques ou pelas colunas do XLSX e a retenção funcionar como indicado.
Qualquer falha de associação, exportação ou perda silenciosa de decisão
bloqueia esse aceite. Medir ganho humano antes de anunciar benefício.

**Adiar o acesso remoto com dados reais** enquanto faltarem autenticação de
convidados, isolamento entre contas para leitura, revisão, download, exclusão e
cancelamento, armazenamento privado, política de expiração operacional,
isolamento de processos e quotas globais. Testar com duas contas e IDs conhecidos,
validar o procedimento de recuperação e confirmar autorização do responsável
pelos dados. A lista de controles está no [Dia 6](DIA_6.md).
