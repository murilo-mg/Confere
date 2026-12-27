# Dia 4 — revisão e exportação local (27/12/2026)

Base: Dia 3 já aplicado na pasta local, motor determinístico e manifesto v1.
A entrega é um patch incremental sobre esse estado, não inclui publicação.

## Entrega implementada

- **Interface Confere:** visual próprio em verde profundo, limpo e operacional.
  Resumo visual por grupo, distribuição proporcional, fila de decisões e
  fontes com hash/contagem; tabela com filtros de estado e revisão, busca
  por chave/ID, paginação e estado vazio. Painel lateral modal com campos A/B,
  B−A, motivos, referência por linha/coluna, chaves e histórico.
- **Revisão:** Ciente, Investigar, Resolvido externamente; observação opcional,
  eventos separados. Histórico temporário ou SQLite privado persistente,
  associado ao hash exato do manifesto. Conflito explicitamente recusado.
- **Exportação XLSX:** sete abas, incluindo regras, evidências e eventos; valores
  decimais preservados como texto, fórmulas/URLs não executáveis. Snapshot do
  histórico e geração em thread, só uma por vez.
- **Sessão local:** CLI review --demo ou --manifest, sem upload. Bind loopback,
  Host/Origin/token, CSP e limites de mensagem. Não há login remoto.

## Fluxo

1. Gerar o manifesto com compare (ou abrir --demo).
2. Filtrar pendências pelo estado do motor ou ausência de decisão.
3. Abrir grupo, conferir A/B e evidência na fonte.
4. Registrar decisão sem modificar regras nem resultado original.
5. Exportar uma fotografia integral do resultado e das decisões.

A interface não implanta o piloto, não edita planilhas e não sugere
correspondência por IA. O operador precisa validar o perfil e as regras.
Veja [pesquisa](PESQUISA_DIA_4.md), [revisão](REVISAO_DIA_4.md) e
[Dia 5](DIA_5.md).
