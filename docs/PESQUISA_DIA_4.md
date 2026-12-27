# Pesquisa de interface, revisão e exportação — Dia 4

A proposta foi revisitar a área de UX como nos outros projetos, sem precisar
copiar interfaces proprietárias. Prioridade: trabalho administrativo enxuto,
leitura rápida, rastreabilidade, uso local e uma identidade visual própria.

| Fonte consultada | Decisão de projeto |
|---|---|
| [Carbon Design System: Data table](https://carbondesignsystem.com/components/data-table/usage/) e [código do guia](https://github.com/carbon-design-system/carbon-website/blob/main/src/pages/components/data-table/usage.mdx) | Tabela sem excesso de ações, filtros e busca próximos, paginação abaixo, detalhe sob demanda. |
| [GOV.UK: Table](https://design-system.service.gov.uk/components/table/) | Contagens numéricas alinhadas à direita, números tabulares, dividir volume em páginas. |
| [Nielsen Norman Group: Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/) | Separar contexto geral de evidências; modal lateral com dados de A/B, histórico e detalhes; totais expandíveis. |
| [Microsoft: Cash application in advanced bank reconciliation](https://learn.microsoft.com/en-us/dynamics365/finance/cash-bank-management/apply-cash-adv-bank-rec) | Operações de conciliação podem ter etapa distinta de revisão. No Confere, decisão não é aprovação ou contabilização e não altera o estado do motor. |
| [W3C WAI: Dialog Modal](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/), [Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible) | Dialog nativo, foco inicial no fechamento, retorno ao acionador, Escape, estados textuais e foco visível. |
| [SQLite Atomic Commit](https://sqlite.org/atomiccommit.html) | Eventos separados, transação e conflito otimista. Não prometer histórico inviolável. |
| [OWASP CSV Injection](https://community.owasp.org/attacks/CSV_Injection), [OWASP WSTG spreadsheet injection](https://wstg.owasp.org/latest/11-Injection/12-CSV_Injection/) | Não exportar conteúdo como fórmula nem confiar em prefixo CSV; XLSX com tipo string forçado e teste de reabertura. |
| [openpyxl optimized modes](https://openpyxl.readthedocs.io/en/stable/optimized.html) | Write-only para grandes volumes, estilos de cabeçalho e células textuais; já é dependência de runtime. |
| [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [MDN CSP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP) | Token de sessão em cabeçalho, origem/Host, bind local e política CSP restrita. Nenhum CDN. |

## Sistema visual próprio

Verde-pinho para navegação, fundo mineral claro, superfícies brancas, verde
para correspondência, âmbar para divergência, azul/violeta para exclusivos,
lilás para duplicidade e vermelho para inválido. Estados sempre têm texto,
não dependem apenas de cor. Hierarquia: perfil → indicadores → distribuição
e decisões → fontes → tabela → detalhe da evidência. Contagens de grupos
não são contagens de registros. Sem imagens decorativas, carrosséis ou texto
de preenchimento; a evidência é o conteúdo principal.

HTML/CSS/JS nativos foram escolhidos para reduzir dependências e permitir
execução local simples, sem build Node. Gráfico Canvas com alternativa textual
e legenda. CSS responsivo adapta a barra lateral, cartões e modal; tabela
horizontalmente rolável em telas pequenas. Não alegar conformidade WCAG
completa sem testes reais de navegador e tecnologia assistiva.

## Alternativas adiadas

- React/Vue/TanStack Table: interessantes para interface e virtualização
  maiores, mas desnecessários neste corte; avaliar após medir a UX do piloto.
- HTMX/Jinja: renderização server-side é alternativa. REST local + JS pequeno
  permite compartilhar o motor sem carregar documentos no HTML inicial.
- Upload, streaming, autenticação gerenciada e persistência remota: não
  implementar antes das portas de segurança e autorização.
- Decisões em localStorage: rejeitadas para dados sensíveis e concorrência.
  SQLite local opcional; somente token de sessão no sessionStorage.
