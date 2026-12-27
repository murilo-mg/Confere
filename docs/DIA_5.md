# Dia 5 — proposta: preparar execução operacional segura

Planejamento, não implementação. Priorizar a experiência real antes de abrir
piloto: validar o recorte com amostras autorizadas/sintéticas e medir tempo e
qualidade contra o fluxo manual.

1. Fluxo unificado local de seleção de arquivos e perfil, sem envio à rede:
   confirmação de layout, preview de cabeçalho, validação e lançamento
   isolado do motor. Não implementar upload remoto por atalho.
2. Avaliar persistência de metadados/executões e retenção controlada;
   reaproveitar manifesto e eventos, não regravar resultados.
3. Separar worker e servidor, timeout, quotas e cancelamento; medir
   concorrência e limites de memória/disco, corpus hostil e falhas.
4. Definir autenticação, autorização por usuário/execução e armazenamento
   privado antes de considerar acesso pela internet.
5. Validar em navegador desktop/mobile e tecnologia assistiva; feedback do
   operador, estados vazios, erros, progresso e recuperação de falhas.

A abertura remota depende de consentimento, dados autorizados e portas de
segurança completas. Não confundir demo local com produto implantado.
