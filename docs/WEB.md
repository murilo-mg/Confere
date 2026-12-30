# Piloto web privado

## Primeiro acesso

Use um navegador Chromium atualizado em um dispositivo de confiança.
Abra o endereço HTTPS fornecido pelo operador. Cole apenas o seu código
no campo de acesso. Guarde o código como senha e nunca o inclua em URLs,
chamados, capturas de tela ou commits.

1. Experimente **Pedidos e notas**. Confira a chave e a tolerância de 0,01.
2. Confirme e abra o grupo 002. A diferença de B menos A deve ser 25.
3. Registre uma decisão, escreva uma observação e salve a revisão.
4. Filtre o resultado. Baixe o XLSX e verifique os sete grupos e as 13
   linhas de origem, inclusive os itens que o filtro escondeu.
5. Inicie outra conferência com **Estoque**. Verifique os seis grupos,
   a chave composta e a diferença de um dia em 0002/A.
6. Encerre pelo botão **Sair** e feche todas as abas do piloto.

Para um teste com outros dados, use cópias fictícias. Escolha um arquivo
em cada lado. Ajuste o registro do cabeçalho e o separador, confira os
títulos e configure os campos. O relatório inclui nomes dos arquivos,
registros de origem, valores escolhidos e observações em texto. Proteja as
cópias baixadas. A decisão humana fica separada do resultado calculado.

Consulte o [guia do Dia 8](DIA_8.md) para planilhas com títulos e totais.

## Limites desta edição

- Até 4 MiB por arquivo, 10 mil registros de dados, 64 colunas, 100 mil
  células e 2.048 caracteres por célula. Até oito regras, sem reutilizar
  uma coluna. Linhas totalmente vazias são ignoradas.
- CSV em UTF-8 ou Windows-1252 com vírgula, ponto e vírgula ou tabulação. Aspas duplas
  protegem separadores e quebras de linha. A posição é o registro lógico.
- XLSX com seleção de uma aba visível por arquivo, ZIP com até 128 entradas e 16 MiB
  descompactados no total. O intervalo escolhido exige valores, sem fórmulas,
  mesclagens, links ou linhas ocultas. Filtros ativos e colunas ocultas
  bloqueiam a aba. Filtros sem critérios são aceitos. Abas auxiliares não participam da comparação. Formatos complexos podem ser recusados.
- A chave padrão é textual, com até 180 caracteres por parte. Para aceitar
  também inteiros não negativos do XLSX, informe de 1 a 15 dígitos.
  Preserve códigos como texto já na origem sempre que possível.
- Texto exato distingue maiúsculas, acentos e espaços. Decimais textuais
  seguem pt-BR, até seis casas. A tolerância é absoluta e inclusiva.
  As datas aceitam DD/MM/AAAA, AAAA-MM-DD ou números inteiros do Excel
  nos sistemas 1900 e 1904, exceto o dia fictício 60 do sistema 1900.
  Datas seriadas válidas são exibidas em ISO na regra de data.
- Os resultados usam memória da aba. Não há histórico, sincronização ou
  retomada. O motor Python, a API de loopback e os manifestos continuam
  na versão local. Não exponha a porta local à internet.

## Operação e privacidade

A tela de entrada e o CSS são públicos. O Worker verifica a origem dos
formulários e exige uma sessão válida para servir a interface de trabalho
e os módulos. O acesso é por posse de código, sem cadastro ou autenticação
multifator. Há dois códigos independentes. A distribuição é manual.
Não existe limite de tentativas por usuário implementado na aplicação.

O Worker recebe o código de acesso por POST via HTTPS. Os arquivos,
observações e resultados ficam no navegador. O provedor de hospedagem
processa metadados de conexão. O site não inclui analytics, bibliotecas
externas, banco de dados ou um endpoint de upload. A política de conteúdo
bloqueia conexões de scripts e incorporação em frames.

O cookie assinado dura uma hora. Sair remove o cookie no navegador atual.
A expiração não apaga uma aba já carregada, downloads, cópias do navegador
ou sessões em outros dispositivos. Em caso de perda, troque o resumo do
código comprometido. A troca invalida sessões desse código na próxima
requisição. Troque a chave de assinatura para invalidar todas as sessões.
Para suspender o serviço, desative o domínio do Worker e confira as rotas.

O piloto serve para ensaios com dados fictícios. Antes de usar informações
de trabalho, obtenha autorização, valide os formatos e gabaritos, revise
identidade, controles de acesso, disponibilidade e retenção no dispositivo.
Consulte também o [roteiro de validação](DIA_7.md).

## Testes e publicação

A partir da raiz com Node 24, Python e as dependências de desenvolvimento,
execute os comandos abaixo. A etapa Chromium usa Playwright já instalado,
OpenSSL e um servidor HTTPS efêmero em loopback com credenciais de teste.

```bash
node web/build.mjs
node web/test.mjs
uv run --locked --all-groups python scripts/generate_xlsx_examples.py
uv run --locked node web/smoke.mjs /caminho/playwright/index.mjs
```

Publique somente o módulo ES gerado em `web/dist/worker.mjs` no Cloudflare
Workers. Servir o diretório estático diretamente ignora o controle de acesso.
Configure `HOST` com o nome exato do host, sem o protocolo.
Gere dois códigos aleatórios independentes de 32 bytes em base64url
sem preenchimento. Configure `ACCESS_0` e `ACCESS_1` como segredos com os
respectivos resumos SHA-256 em hexadecimal minúsculo, sem incluir a quebra
de linha no cálculo. Use um segredo independente e aleatório de pelo menos
32 bytes em `SESSION_KEY`. Desative URLs de prévia. Não versione os códigos
nem as configurações secretas. O push executa a validação, sem publicar
automaticamente novas versões.
