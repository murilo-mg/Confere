# Segurança e privacidade — piloto privado

O usuário pretende usar a aplicação pela internet, mas o Dia 3 implementa ingestão e comparação locais,
sem upload, login nem armazenamento remoto de arquivos reais. **Não publicar dados reais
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

## Controles locais implementados no Dia 2

- Arquivos regulares limitados em bytes, sem extração ZIP ou execução de
  Office, links ou fórmulas; snapshots imutáveis em memória e verificação
  pontual de identidade/hash ao final. Symlink final e FIFO rejeitados no Linux;
  não é sandbox de caminhos para upload.
- Allowlist de partes e relações OOXML internas, limites de ZIP e XML,
  descompressão via zipfile com verificações de leitura/CRC; metadados e formatos
  ambíguos recusados. Não é validador forense completo de ZIP ou OOXML.
- defusedxml com DTD/entidades/recursos externos proibidos; quantidade de
  elementos, profundidade, atributos, partes, tabelas de strings e células
  limitadas. Escopo deliberadamente menor que Excel.
- CLI padrão sem valores de células em prévia, diagnósticos sem conteúdo
  das células. Nomes de arquivo/aba, hash e coordenadas continuam presentes;
  não são apropriados para logs públicos. `--show-values` é local e explícito.

Na revisão, validação preliminar do diretório central ZIP32 limita a quantidade
de entradas antes de instanciar ZipFile; contratos JSON também usam leitura
regular limitada. Limites adicionais: 16 milhões de caracteres decodificados
por arquivo, 1 milhão de valores mapeados e 32 milhões de caracteres mapeados
somados por execução, inclusive reaproveitamento de uma coluna por regras.
O valor efetivamente lido por ZipExtFile não constitui auditoria completa do
stream comprimido; controles de isolamento e timeout continuam essenciais.

O parser foi testado localmente com corpus sintético hostil, mas os limites
não substituem isolamento de processo, timeout, controle de concorrência, quotas
de rede/disco, autenticação ou autorização. Esses controles continuam obrigatórios.

## Controles adicionais do Dia 3

- Chave inválida não pareia; duplicatas não são descartadas ou multiplicadas.
  O manifesto conserva as contagens de origem e registra evidências das chaves
  e campos comparados. A validação recalcula diferenças e estados. Não é prova
  de autenticidade do conteúdo ou da veracidade das operações da empresa.
- O consumidor não retorna resultado se alguma região não foi consumida ou
  se a verificação pontual do hash/identidade final falhou. Os arquivos podem
  ser alterados depois dessa verificação; não se trata de bloqueio transacional.
- Teto de 20 mil registros somados, 100 mil valores mapeados e 16 MiB de JSON
  no motor; a leitura e a árvore Pydantic ainda consomem memória adicional.
  A execução acima do orçamento é recusada, sem truncamento.
- Resumo de CLI sem valores/chaves por padrão. Totais e manifesto exigem opções
  explícitas. O JSON contém dados potencialmente pessoais/empresariais, não é
  anonimizado nem criptografado automaticamente. Usar `data/` ou `exports/`
  privados e ignorados pelo Git; nunca incluir relatório real em commit.
- Arquivo temporário com permissão 0600 (ou mais restritiva pelo umask);
  sincronização do conteúdo e publicação atômica por hard link sem sobrescrever.
  Linux/POSIX com suporte local; pasta final não segue symlink, tem proprietário
  operador e não permite escrita a grupo/outros. Diretórios ancestrais e
  ambiente devem ser confiáveis. Não promete resistência a mesmo UID,
  ACLs especiais, falha de disco/energia, ou durabilidade do diretório.
  Falha abrupta pode deixar temporário privado; limpar conforme política.
- Nenhum endpoint recebeu upload, exportação ou execução. Permanecem as portas
  de autorização, autenticação, isolamento, quotas, timeout, retenção e piloto.

## Controles adicionais do Dia 4

- CLI review com bind 127.0.0.1, portas locais 1024–65535, proxy headers
  desativados e access log desativado. Host exato, Origin local para mutações,
  token aleatório no fragmento e cabeçalho de API; sem CORS, cookies ou CDN.
  CSP restrita, no-store e frame-ancestors none. A shell não contém dados;
  endpoints exigem token. Não é autenticação de usuários nem defesa completa
  contra programas ou extensões maliciosos do mesmo computador. Não exponha à rede.
- Nenhum upload, API de seleção de caminho ou execução de fórmulas; manifesto
  validado previamente pelo operador. Limites do Dia 3 aplicados à revisão.
- Decisões separadas em SQLite opcional ou memória; arquivo 0600 e pasta 0700
  sem symlinks finais/hardlinks do banco. Ambiente/ancestrais confiáveis.
  Transação e associação ao hash exato, conflito se outra aba/processo mudou
  a revisão. Até 40 mil eventos e 8 MiB de JSON por manifesto; requisição
  16 KiB, nota até 2 mil caracteres. Não há criptografia ou autenticação
  multiusuário, retenção automática nem proteção contra manipulação pelo
  proprietário do banco. Arquivo pode crescer com múltiplos manifestos.
- Exportação XLSX em memória de saída, usando openpyxl write-only e temporários
  internos durante geração. Texto explicitamente literal, sem links/fórmulas,
  rejeição de controles e textos excessivos; preservar o manifesto original.
  Teto final de 24 MiB de XLSX, não teto de RSS/disk. Uma exportação concorrente
  por sessão, snapshot de eventos. Falha abrupta pode deixar temporários
  internos privados, que precisam de limpeza pelo operador.
- Browser guarda token na sessão da aba, não dados no localStorage. O token
  expira ao encerrar o processo. O endereço não deve ser compartilhado.
  Saída XLSX pode ficar na pasta Downloads; tratar como informação sensível.
- Preview HTML usa apenas corpus fictício, sem rede ou persistência; não
  utilizar como aplicação real.

## Controles adicionais dos Dias 5 e 6

- Workbench: origens locais exatas, token por sessão, rotas de ação sem
  corpo, nenhuma API de caminho/upload. Seleção de arquivos no terminal.
- Processos de preparação/comparação têm tetos de CPU, AS, tamanho de arquivo,
  prazo de parede e cancelamento. Processo filho sem shell e ambiente mínimo.
  Não há isolamento de UID, namespace, filesystem ou rede contra código
  comprometido; não é um sandbox. A exportação continua em thread.
- Diretório privado dedicado com bloqueio local, arquivos não reutilizados,
  manifesto validado e SQLite por execução. Retenção opt-in; exclusão normal
  da execução temporária e limpeza dos diretórios elegíveis após 24 h na
  próxima invocação. Limite de oito execuções por raiz, 24 MiB no arquivo
  principal SQLite; journals, exportações e memória do servidor não estão
  sob uma quota agregada. Ancestrais confiáveis; sem FS de rede.
- O manifesto confirma conteúdo, não autenticidade externa. Mudança detectada
  após a prévia impede publicação; não existe bloqueio dos originais contra
  outros programas. Ausência de resultado parcial não prova segurança hostil.
- Não abrir serviço remoto até implantar identidade, autorização por objeto,
  upload e worker realmente isolados, quotas globais, política de retenção
  e testes de acesso cruzado. Ver [Dia 6](DIA_6.md).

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
- Limites padrão do leitor local: 10 MiB/arquivo, 50 mil registros/origem, 100
  colunas/região, 1 milhão de células selecionadas no total, ZIP expandido até 100 MiB
  e 2 mil partes. Além disso, varredura de até 100 mil linhas e 256 colunas por
  aba/CSV, 1 milhão de células observadas por aba/CSV, 3 milhões de elementos XML
  na validação inicial por pacote, 32 MiB por parte XML e 4 MiB por metadado.
  Há limites adicionais de estrutura XML e strings. Esses limites não são
  garantia de capacidade nem proteção contra todos os ataques.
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
