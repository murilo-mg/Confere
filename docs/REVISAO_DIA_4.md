# Evidências e limites — Dia 4

## Verificação

- Python 3.12.3: 252 testes passaram, cobertura de linhas e ramos 89,33%
  (meta: 80%). Motor 99%, armazenamento de revisões 94%, API de revisão 88%,
  exportação 97%.
- Ruff: lint e formatação aprovados, 37 arquivos. Node: sintaxe do JS da
  aplicação e do JS embutido na prévia aprovadas.
- Ambiente isolado: a execução de TestClient precisou de um despertador
  externo no loop asyncio, pois a sandbox impedia socketpair.send.
  Não foi inserida essa adaptação no código ou nos testes versionados.
- Testes de filtros e paginação, decisões, concorrência de revisões, vínculo
  com manifesto, sessão, limites do HTTP, exportação e snapshot concorrente.
- O XLSX foi reaberto e verificado; texto iniciado com "=" e URLs permanecem
  texto. Nenhuma dependência adicionada ou alterada no lock.
- Prévia estática gerada a partir da API com dados sintéticos. Simula revisão
  na memória da página; exportação real e persistência apenas na aplicação.
- Não houve validação visual com navegador: a sandbox bloqueou Chromium,
  servidor local e abertura file://. Verificar layout e teclado em navegador
  real antes do piloto. Contraste textual das cores principais verificado
  (razões de 5,22:1 a 13,28:1); isso não representa auditoria WCAG completa.
- Python 3.13 e auditoria online de dependências pendentes na CI/remoto.

## Medições exploratórias

Dados sintéticos, uma execução por tamanho, comparação e exportação em
processo local. Pico de RSS inclui a comparação e trabalho anterior;
não representa uma medição isolada de memória da exportação.

| Pares | Exportação (s) | XLSX (bytes) | Pico RSS (MiB) |
| ---: | ---: | ---: | ---: |
| 1.000 | 2,208 | 172.828 | 70,7 |
| 10.000 | 25,269 | 1.614.092 | 280,5 |

Os grupos foram contados depois de reabrir o XLSX. A exportação usa uma
thread e snapshot dos eventos, com concorrência de geração limitada a um.
Não extrapolar esses números para outros volumes ou infraestrutura.
A geração síncrona na visão do operador pode demorar; medir no piloto
e considerar job assíncrono com cotas se necessário.

## Limites restantes

Interface local, não expor à internet. Não há autenticação de usuários,
upload remoto, isolamento multiusuário ou implantação. Revisões SQLite
são um histórico operacional, não trilha inviolável contra o próprio
usuário do sistema. Nenhum arquivo real de terceiros foi usado. Validar
a rotina e regras com o operador; o Dia 5 deve tratar segurança do piloto.
