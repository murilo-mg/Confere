# Dia 3 — plano preliminar: motor determinístico

Este documento é planejamento, não implementação.

- Consumir as duas regiões em passagem única por `open_pair` e preservar referências; não publicar
  nenhum resultado antes de o contexto terminar com sucesso.
- Índices por tupla de chaves normalizadas; chaves ausentes/inválidas isoladas,
  duplicidades pendentes mesmo se só ocorrerem de um lado, sem junção cartesiana.
  Comparar exclusivamente pares únicos. Ordenação determinística.
- Comparações decimal, textual e data conforme o perfil. Contexto decimal
  explícito suficiente para o intervalo contratual; tolerância inclusiva,
  sem arredondamento implícito. Campo inválido precede divergência. Fórmula
  é pendência; não avaliar fórmula.
- Casos classificados matched/divergent/only_left/only_right/duplicate/invalid
  com evidências de ambas as fontes quando aplicável. Manifest v1 revalidado
  e reconciliado contra as contagens independentes do leitor.
- Testar contra `expected.json` de pedidos/notas e estoque em ambos os formatos;
  testar permutação das linhas, determinismo, chaves compostas, duplicidades,
  valores ausentes, precisão-limite e invariantes com Hypothesis.
- Medir memória/tempo do motor com corpus crescente, regiões largas e muitos
  grupos; guardar somente chave, referência e campos necessários no índice; não introduzir banco,
  interface web ou fuzzy matching para mascarar chaves inconsistentes.

Critério: produzir manifesto local verificável, com explicação de cada resultado,
sem perder ou duplicar registros; testes e documentação atualizados. Não representa
ainda um piloto seguro pela internet.
