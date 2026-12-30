# Dia 6 — operação, recuperação e preparação do piloto local (29/12/2026)

O Dia 5 unifica a passagem de dados para revisão local; o Dia 6 consolida
a execução controlada, retenção, repetibilidade, critérios de aceite e as
portas para um futuro piloto. Não é lançamento público.

## Execuções gerenciadas

| Controle | Implementação |
|---|---|
| Diretório | `data/workbench/` privado; marcador exclusivo, identificador aleatório por execução, arquivos 0600 e diretórios 0700 |
| Exclusividade | flock em uma raiz local; uma sessão, um worker por vez, segunda sessão rejeitada |
| Worker | processo filho sem shell, ambiente mínimo, stdin/stdout/stderr descartados, logs de erro categóricos; 60 s de prazo de parede por etapa, alarme de 65 s no filho |
| Tetos | 768 MiB de espaço virtual do filho, 45 s de CPU, 32 MiB por arquivo escrito pelo filho, core dump desabilitado; limites existentes de ingestão/motor |
| Resultado | prévia ≤2 MiB; manifesto ≤16 MiB validado pelo processo principal; sem publicação antes da confirmação e validação |
| Revisão | SQLite dedicado, limite de páginas equivalente a até 24 MiB para o arquivo principal; 8 MiB de payload de eventos; exportação XLSX existente |
| Retenção | padrão temporário; `--keep` só conserva resultado validado; máximo de 8 diretórios identificados; exclusão explícita por ID, expiração elegível após 24 h |
| Recuperação | retomada somente de execução retida e válida; hash dos bytes retidos, existência do histórico e associação ao perfil/fontes novamente verificados |
| Privacidade | API local protegida por token de sessão, Host/Origin exatos, mutações com origem obrigatória; sem endpoints de upload ou de caminhos arbitrários |

Os limites de processo não são quota global de disco ou memória do sistema.
O servidor também decodifica o manifesto em memória e a exportação existente
opera em thread (não no worker limitado); journals SQLite e temporários de
exportação podem consumir bytes adicionais. Uma falha abrupta pode deixar
arquivos privados até a próxima limpeza. A exclusão não é apagamento seguro
de SSD, logs de sistema, backups ou arquivos exportados pelo usuário.
O diretório e seus ancestrais precisam ser confiáveis e em FS local, e duas
raízes distintas não compartilham a quota. A expiração é aplicada na próxima
abertura de `workbench` ou `runs`, não em tempo real em sessão aberta.
Não apontar ferramentas externas ao diretório enquanto a bancada estiver ativa.

## Fluxo de retenção e recuperação

Use `--keep` no comando workbench apenas se quiser reabrir a execução:

```bash
uv run --locked python -m confere runs
uv run --locked python -m confere workbench --resume ID_DA_EXECUCAO
uv run --locked python -m confere runs --delete ID_DA_EXECUCAO
```

`runs` imprime IDs, data de criação Unix e se a execução foi retida,
sem nomes das planilhas ou valores. A exclusão é restrita a diretórios
reconhecidos; não há comando de exclusão de caminho arbitrário. O TTL
padrão vale para qualquer execução gerenciada abandonada ou retida.
Use uma raiz nova e privada se alterar `--workspace`.

### Compatibilidade na segunda revisão

A bancada revisada confirma a associação do SQLite ao ID, manifesto e prévia
antes de exibir o histórico. Uma execução criada no patch inicial não contém
essa associação. Para preservar decisões antigas, antes da atualização exporte
o relatório com a versão anterior ou use o comando `review --manifest ... --db ...`
com cópias privadas verificadas do mesmo par. A bancada nova recusa a retomada
automática de bancos sem vínculo. Não há migração destrutiva. O formato do
manifesto e o comando de revisão avulsa são compatíveis com o Dia 4.

Um item com `warning: invalid_retention` não pode ser retomado. A limpeza
depois de 24 h ainda vale para diretórios com marcador de propriedade válido.
A vinculação detecta trocas acidentais e não autentica alterações realizadas
por uma pessoa com controle dos arquivos locais.

## Critérios do piloto

Antes de entrada real: autorização do responsável pelos dados, amostras
sintéticas/anonimizadas reproduzindo tarefas reais, gabarito independente,
dois fluxos completos e revisão humana dos casos ambíguos.
Medir tempo de conferência manual vs. ferramenta no mesmo corpus,
falsas aprovações, pendências classificadas, tempo de revisão e retrabalho.
Não confundir desempenho computacional com ganho confirmado da rotina humana.

A validação em ambiente real precisa incluir Chromium, mobile, teclado e
tecnologia assistiva. O script opcional `scripts/smoke_workbench.mjs` verifica
navegador/fluxo/exportação e não modifica as dependências do projeto.

## Dia 7 — fechamento do piloto local e decisão de implantação

Consulte o [plano pesquisado e o roteiro para o operador](DIA_7.md).

1. Confirmar os fluxos das conferências reais (sem colocar documentos no Git).
2. Executar suíte, navegador e auditoria de dependências em ambiente com rede.
   Testar restauração, abandono, exclusão, exportação e acessibilidade.
3. Preparar perfil real autorizado, comparar com gabarito manual independente
   e documentar divergências e falsos positivos. Critério: nenhum caso
   ambíguo aprovado automaticamente e todas as divergências do gabarito
   rastreáveis; medir tempo, não prometer porcentagem sem observação.
4. Decidir se piloto local já serve ao operador; caso a internet seja
   necessária, cumprir as portas descritas abaixo antes de abrir dados.

### Futuro piloto privado via internet: portas de aceite

- Identidade OIDC gerenciada com allowlist de convidados, sessão HTTPS e
  validação de assinatura, issuer, audience, expiração; evitar senhas próprias.
- Identificador estável issuer + subject e proprietário em todas as operações,
  inclusive consulta, revisão, download, cancelamento, exclusão e expiração.
  Testar contas A/B tentando acessar IDs conhecidos de outra conta.
- Armazenamento privado por execução, upload limitado antes de parse, worker
  sob usuário/namespace distinto sem acesso à rede e com quotas de recursos
  agregadas, fila de jobs e identificação de estados persistentes.
- Backups de temporários desativados por padrão; retenção definida pelo
  responsável, monitoramento sem valores/caminhos/tokens, teste de recuperação
  e reversão. Nenhum domínio, cobrança ou serviço contratado sem decisão.
- Gate explícito: não publicar servidor loopback por túnel ou proxy; enquanto
  os controles multiusuário não existirem, o objeto de aceite é piloto **local**.

O escopo de sete dias organiza incrementos técnicos, não comprova que todos os
pré-requisitos de um serviço remoto podem ser satisfeitos no último dia.
