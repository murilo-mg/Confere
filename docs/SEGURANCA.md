# Segurança e privacidade — piloto privado

O usuário pretende usar a aplicação pela internet, mas o Dia 1 não implementa
upload, login nem armazenamento de arquivos reais. **Não publicar dados reais
ou habilitar upload remoto até cumprir as portas de segurança abaixo.**

A revisão do Dia 1 aplica cabeçalhos defensivos à página de estado, desativa
OpenAPI, valida JSON local e inclui uv audit na CI. Não substitui nenhuma das
portas de autenticação, ingestão, isolamento ou operação descritas abaixo.

## Modelo de ameaças

| Ameaça | Controle a implementar | Critério verificável |
|---|---|---|
| Acesso por terceiro | Provedor OIDC/SSO com lista de convidados; HTTPS obrigatório; rotas privadas negam por padrão. | Usuário não convidado recebe rejeição; sem autenticação não acessa dados. |
| Acesso a execução de outro usuário | Identidade estável (issuer + subject), autorização por proprietário em toda operação, inclusive download, revisão e exclusão. | Teste com A/B acessando IDs conhecidos um do outro é negado. |
| Confiança indevida em proxy ou token | Aplicação não exposta diretamente; verificar assinatura, issuer, audience e expiração via biblioteca validada; não aceitar header vindo da internet como identidade. | Token/header falsos rejeitados, rotação de chaves e logout avaliados. |
| CSRF / XSS / sessão roubada | Cookies Secure, HttpOnly, SameSite apropriado; CSRF em mutações; templates com escape; CSP e headers seguros. | Testar origens inválidas, HTML vindo de células e expiração de sessão. |
| Exaustão de CPU/disco/memória | Limites de corpo antes de parse, limites por arquivo/ZIP/células e concorrência, prazo de processamento, worker isolado e sem rede. | Arquivos enormes, ZIP de expansão excessiva e concorrência controlada falham sem comprometer o serviço. |
| Arquivos maliciosos | Lista de formatos, validar conteúdo real; nomes internos aleatórios; rejeitar macros e partes não suportadas; parser XML seguro; não executar fórmulas/links. | Corpus hostil é recusado ou marcado; originais nunca alterados. |
| Exportação ativa | XLSX novo com strings explícitas, conversão automática de fórmulas/URLs desligada, sem fórmulas originadas do usuário. | Abrir e reabrir no Excel e LibreOffice, validar tipo das células. |
| Vazamento via logs ou backups | Não registrar valores, tokens, conteúdo, caminhos locais; storage privado e criptografia em trânsito/repouso no ambiente escolhido; política de backup separada. | Inspeção dos logs e configurações com arquivos sintéticos, restauração testada. |
| Retenção excessiva | Exclusão explícita; expiração automática por execução; perfis separados; política de backup e eliminação verificáveis. | Após exclusão ou expiração não há downloads nem acesso por outra sessão. |
| Dependência comprometida | uv.lock, CI sem permissões de escrita, ações fixadas por SHA, auditoria de dependências e revisão de atualização. | CI verde, inventário e vulnerabilidades relevantes tratados. |

## Dados e operação

- Usar exclusivamente exemplos sintéticos ou anonimizados até autorização da empresa.
- Piloto por convite; identidade gerenciada, sem implementação artesanal de senhas.
  Provedor, domínio, localização de armazenamento, orçamento e termos dependem do
  responsável. Não ativar cobrança ou abrir domínio sem decisão.
- Proposta para validar com responsável: até 24 h de retenção de arquivos e resultados
  temporários após execução, opção de exclusão imediata; perfis apenas com regras.
  Exportações do usuário ficam sob responsabilidade dele. Backups de dados
  temporários não devem ser ativados por padrão. A política precisa ser aceita.
- Nenhuma API de LLM, telemetria de conteúdo ou serviço público de compartilhamento.
- Limites iniciais candidatos: 10 MiB/arquivo, 50 mil registros/origem, 100
  colunas/região, 1 milhão de células selecionadas no total, ZIP expandido até 100 MiB
  e 2 mil partes. Ainda precisam ser aplicados e medidos no parser. Esses limites
  não são garantia de capacidade ou proteção contra todos os ataques.
- A rota /healthz é deliberadamente sem dados de usuário. O servidor de desenvolvimento
  deve ser iniciado em 127.0.0.1. Demo pública sem documentos fornecidos por terceiros.

## Referências

- [OWASP ASVS 5.0](https://asvs.owasp.org/)
- [OWASP File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP CSV Injection](https://community.owasp.org/attacks/CSV_Injection)
- [OpenID Connect Core, errata 2](https://openid.net/specs/openid-connect-core-1_0.html)
- [ANPD — Guia de segurança para agentes de pequeno porte](https://www.gov.br/anpd/pt-br/centrais-de-conteudo/materiais-educativos-e-publicacoes/guia-orientativo-sobre-seguranca-da-informacao-para-agentes-de-tratamento-de-pequeno-porte)

A implementação e a avaliação de segurança são obrigatórias antes do piloto
com dados reais. Seguir esta lista não comprova, por si só, conformidade legal.
