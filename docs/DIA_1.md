# Dia 1 — fundação do Confere

Data: 21/12/2026. Versão de desenvolvimento: 0.1.0.

## Descoberta e escopo

Resposta inicial do responsável: as conferências do usuário piloto são variadas.
O uso desejado é pela internet, em um piloto privado. Ainda faltam três exemplos
observados, formatos reais, volume, regra de retenção autorizada e linha de base.
Não há evidência de que um processo específico use exatamente as planilhas dos
exemplos. Pedidos/notas e estoque foram escolhidos como cenários sintéticos distintos,
não como exigências comerciais.

Hipótese do MVP: comparar duas regiões selecionadas em XLSX/CSV, mapear chaves
simples ou compostas e regras de texto, decimal e data, localizar inconsistências,
investigar evidências e exportar. O perfil será genérico e reutilizável entre
execuções compatíveis. Primeiro suportar relação 1:1; agrupar duplicidades para
revisão em vez de cruzar linhas arbitrariamente. Não executar fórmulas nem IA.
Não incluir OCR, integrações, cruzamentos irrestritos, treinamento ou regras livres.

## Entregue

- Aplicação FastAPI mínima (página de estado e /healthz), sem upload nem persistência.
- Contratos Pydantic versionados, validação explícita e exportáveis como JSON Schema.
- Precisão decimal sem aceitar float; identificação por posições absolutas e cabeçalhos.
- Estados de valor distintos; referências XLSX e CSV com linhas físicas.
- Perfil, fonte, comparação, resultado, evidência, manifesto e evento de revisão.
- Limites configuráveis e verificação de dimensão cumulativa.
- Dois casos sintéticos com quatro CSV, gabaritos e gerador de quatro XLSX deslocados.
- Ambiente uv, lockfile, Ruff, pytest, Hypothesis, CI em Python 3.12/3.13.

## Decisões e pesquisa aplicada

Ver [PESQUISA_DIA_1.md](PESQUISA_DIA_1.md), [ARQUITETURA.md](ARQUITETURA.md)
e [SEGURANCA.md](SEGURANCA.md). Estes documentos refinam o plano de 17/12;
se houver conflito de escopo para a semana, o recorte deste Dia 1 prevalece.
A revisão posterior está em [REVISAO_DIA_1.md](REVISAO_DIA_1.md), com novos
testes e decisões. O lockfile é gerado por uv, não por edição manual.
Não será criado LICENSE novo sem decisão explícita do responsável.

## Critérios de aceite do Dia 1

- [x] Inventário e documentação anterior preservados.
- [x] Contratos importáveis e validações automatizadas.
- [x] Ambiente reproduzível com lockfile.
- [x] Casos de teste com gabaritos conferidos independentemente do motor.
- [x] Especificação das condições de segurança para um piloto privado.
- [x] Aplicação de base inicializável.
- [ ] Observar a rotina real e coletar três exemplos anonimizados autorizados.
- [ ] Confirmar o responsável pela proteção dos dados e política de retenção.
- [ ] Confirmar provedor de hospedagem/identidade e validar o piloto remoto.

A CI remota é uma verificação adicional. O resultado local não constitui
auditoria de segurança nem prova da execução em todos os ambientes.

## Próximo incremento — Dia 2

Ver [plano preliminar refinado](DIA_2.md).

1. Ler CSV com dialeto explícito, codificação definida, preservação da linha lógica
   e intervalo de linhas físicas; rejeitar truncamento, cabeçalho ambíguo e erros
   de largura de linha, sem sumir com registros.
2. Validar XLSX como contêiner OOXML, com limites antes e durante leitura; rejeitar
   arquivos ilegíveis, macros e links/elementos não suportados. Usar openpyxl em modo
   de leitura; não executar Excel nem LibreOffice no servidor.
3. Inspecionar abas/regiões, preservar tipo e coordenada; cabeçalhos sugeridos
   exigem confirmação. Tratar fórmulas como pendência na v1 mesmo com cache.
4. Adicionar normalização explícita de identificadores, datas e valores decimais.
   Confirmar esquema antes de reutilizar perfil.
5. Ampliar corpus: CSV com linha multilinha entre aspas, encoding CP1252, cabeçalhos
   iguais, blanks intercalados, fórmulas com/sem cache, células mescladas, datas
   inválidas e arquivo ZIP hostil limitado.
6. Testar que o original tem o mesmo hash antes/depois.

Não habilitar upload remoto neste incremento até os requisitos do
[plano de segurança](SEGURANCA.md) serem implementados e verificados.
