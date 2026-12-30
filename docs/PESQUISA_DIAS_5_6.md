# Pesquisa aplicada — Dias 5 e 6 (29/12/2026)

| Fonte consultada | Implicação / decisão aplicada |
|---|---|
| Panko, R. R. (1998), [What We Know About Spreadsheet Errors](https://www.i-nth.com/bibliography/what-we-know-about-spreadsheet-errors); [estudos de inspeção](https://panko.com/SSR/InspectionExperiments.html) | Priorizar gabarito independente e revisão de pendências. A bancada mostra as regras antes de comparar; os testes não medem acurácia geral em planilhas empresariais. |
| [OWASP File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) e [OWASP-Hunting: File Upload](https://github.com/OWASP/OWASP-Hunting/blob/main/File-Upload/README.md) | Evitar upload remoto nesta etapa; nomes internos aleatórios de execução, diretórios privados e formatos/tamanho já restritos pelo leitor. Não confiar na extensão isoladamente. |
| [Python 3.12 subprocess](https://docs.python.org/3.12/library/subprocess.html) e [resource](https://docs.python.org/3.12/library/resource.html) | Processo externo sem shell, stdout/stderr descartados, conclusão checada, kill + wait no timeout. Limites explícitos de CPU, AS e tamanho de arquivo; não são sandbox de rede ou prova contra exploração do parser. |
| [SQLite temporary files](https://www.sqlite.org/tempfiles.html) e [WAL](https://www.sqlite.org/wal.html) | Continuar SQLite no mesmo host, transações e banco por execução; não ativar WAL ou FS de rede por padrão. Contabilizar journals e não assumir que a transação engloba vários arquivos. |
| [W3C WCAG 2.2 — Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html), [Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html) e [Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html) | Interface com status/alerta, foco visível, rótulos, confirmação por teclado e layout responsivo; teste de navegador/tecnologia assistiva pendente, nenhuma alegação de conformidade integral. |
| [OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) e [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html) | Piloto remoto exige identidade gerenciada e autorização por objeto em toda requisição. Token de loopback não é substituto. Definir critérios sem criar provedor de login artesanal. |

## Alternativas avaliadas

- **Fila externa e broker**: úteis para múltiplos operadores e retries;
  desnecessários para um operador local e uma execução, aumentariam dependências.
- **API de upload local**: mais intuitiva no navegador, mas introduz nova
  fronteira de corpo HTTP/armazenamento. Nesta versão, a escolha no terminal
  é a única fonte de caminhos. A bancada recebe apenas confirmação de etapa.
- **Banco comum com várias execuções**: possível, mas torna retenção seletiva
  e recuperação mais delicadas. Banco dedicado por execução e lock local
  facilitam descarte e retomada, sem pretender segurança entre usuários.
- **Processo filho vs thread**: o parse/comparação podem monopolizar recursos;
  processo independente permite prazo e cancelamento explícitos. Exportação
  existente permanece em thread e deve migrar para isolamento mais forte
  antes da exposição remota.
- **IA/pareamento fuzzy**: fora do escopo destes dias. Confirmar regras,
  chaves e dados reais antes de avaliar sugestões sem autoaprovação.

As fontes fundamentam decisões de arquitetura, não um selo de segurança.
Os limites iniciais são hipóteses de engenharia para o piloto local e
devem seguir medidas e corpus autorizados. Consulte as evidências da revisão.
