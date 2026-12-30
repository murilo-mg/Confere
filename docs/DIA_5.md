# Dia 5 — fluxo operacional local (29/12/2026)

Base: commit 7f808ef (Dias 3 e 4). A nova bancada não muda o contrato v1,
o motor de comparação ou o fluxo CLI anterior. Funciona no Linux/POSIX.

## Entrega

- Um comando `workbench` recebe perfil, fonte A e fonte B selecionados no
  terminal. A interface local não recebe caminhos, corpo de upload nem arquivos
  de terceiros pela internet.
- Preparação em worker: leitura integral e validação de layout/cabeçalho,
  chaves e campos mapeados. A tela mostra as regiões, dialetos, mapeamentos,
  parâmetros de regras, hashes das fontes/perfil, totais de registros/chaves
  válidas e linhas prontas/pendentes. Não mostra valores de células nessa fase.
- Exige confirmação explícita do operador para iniciar comparação. O worker
  relê o perfil e as fontes; resultado só é liberado se o perfil e as fontes
  tiverem os mesmos conteúdos confirmados. Arquivos originais não são escritos.
- Preparação e comparação têm subprocesso separado, limites e cancelamento.
  Estados: idle, preparing, prepared, comparing, finalizing, ready, failed,
  cancelled. Não existe retry silencioso nem liberação parcial.
- Reutiliza a revisão local do Dia 4, incluindo filtros, decisões, evidências e
  exportação XLSX. O manifesto continua imutável pelo fluxo de revisão.
- Por padrão, encerra a sessão e descarta o diretório integral da execução;
  retenção local por opção explícita e gestão no [Dia 6](DIA_6.md).

## Uso (corpus fictício)

```bash
uv run --locked python -m confere workbench \
  --profile examples/pedidos_notas/profile.json \
  --left examples/pedidos_notas/pedidos.csv \
  --right examples/pedidos_notas/notas.csv
```

Abrir o endereço completo mostrado pelo terminal. Validar fontes, confirmar
os parâmetros, executar e revisar. Para escolher outros arquivos, encerre
a sessão com Ctrl+C e execute uma nova. A seleção e edição do JSON de perfil
continuam pelo terminal/editor; ainda não há designer visual de perfil.
O processo de revisão mantém os controles do Dia 4; o botão de cancelar
interrompe o worker durante preparação/comparação, não a validação final.

## Aceite e limites

A confirmação é de conteúdo e metadados (não de inode entre duas etapas);
a leitura de cada etapa também verifica a identidade e os hashes locais.
Não há garantia de bloqueio dos originais contra outro processo. Um arquivo
que muda depois da comparação não invalida retroativamente o snapshot
representado pelo manifesto.

Os ensaios, as decisões de segurança e os gates pendentes estão nos
[Dia 6](DIA_6.md), [pesquisa](PESQUISA_DIAS_5_6.md) e
[revisão e evidências](REVISAO_DIAS_5_6.md). Os workers não são um sandbox
contra exploração nativa e a autenticação remota não está implementada.
