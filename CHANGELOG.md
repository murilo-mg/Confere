# Histórico de mudanças

## Piloto web — Dia 8, 30/12/2026

- Seleção de intervalo com prévia dos cabeçalhos e contagem de registros.
- Títulos mesclados e totais com fórmula fora do intervalo.
- Datas em ISO e nos calendários do Excel de 1900 e 1904.
- Opção de largura para chaves numéricas e leitura de notação científica.
- Correção da detecção do separador de CSV e opção Windows-1252.
- Relatório com aba, intervalo, origem e datas comparadas em ISO.

## 0.2.0 — Dia 7, 29/12/2026

- Lançador opcional em Tk, exemplos sem janela e histórico com datas locais.
- A bancada diferencia colunas usadas e ignoradas, exige confirmação extra
  para conteúdos iguais e mostra posições em erros estruturais.
- Recusa de notas incompatíveis com XML antes de gravar a revisão.
- Retorno de foco após atualizar a tabela, testes de retomada com XLSX,
  verificação local e automação gráfica no CI. Escopo de piloto local.

## 0.1.0 — desenvolvimento, 21/12/2026

### Dia 1: fundação
- Contratos de perfil, fontes, células, evidências, resultados e revisão.
- Página de estado, CLI de validação/esquemas, CI e lockfile.
- Dois casos sintéticos, testes e documentação de arquitetura/segurança.

### Dia 1: revisão antes do push
- Limites de precisão, revalidação, JSON estrito e coerência de evidências.
- Tipos de célula de origem, formatos por fonte e invariantes do manifesto.
- Cabeçalhos HTTP, auditoria de dependências, piso de cobertura e regressões.
- Manual de desenvolvimento, auditoria documentada e plano de ingestão do Dia 2.

### Dia 2 — 22/12/2026: ingestão e normalização
- Inspeção de CSV/XLSX local, tipos, referências e verificação de originais.
- Leitor OOXML tabular restrito, controles de ZIP/XML e preservação decimal.
- Dialeto explícito, normalização tipada, validação de região, contagens e pendências.
- CLI inspect/prepare e exemplos XLSX com perfis, testes hostis, ensaio de recursos,
  documentação e pesquisa atualizadas. Comparação ainda não implementada.

### Dia 2 — revisão antes do push
- Política explícita de unidades/formatos, filtros ativos e células ocultas.
- Chaves com controles invisíveis e caches textuais órfãos ficam pendentes.
- Limites de conteúdo lógico/mapeamentos, preflight ZIP32 e leitura regular de JSON.
- Compatibilidade com declarações MIME inertes/estilo General customizado do Calc,
  regressões e ensaio opcional com LibreOffice.

### Dia 3 — 27/12/2026: conferência determinística
- Motor local por chaves simples/compostas, duplicidades sem produto cartesiano,
  classificação de pendências e pares únicos antes da comparação tipada.
- Aritmética decimal exata, diferença B−A e tolerâncias inclusivas; todas as
  verificações preservadas mesmo quando uma delas é inválida.
- Manifesto v1 validado com contagem independente e evidências; validação mais
  estrita de valores em verificações pendentes.
- CLI compare, resumo sem valores por padrão, totais por regra opt-in e publicação
  JSON privada sem sobrescrever arquivos. Limites próprios de comparação.
- Gabaritos CSV/XLSX/mistos, oráculo e testes de propriedade, regressões de
  segurança local, benchmark e smoke da CI. Sem dependência nova.

### Dia 4 — 27/12/2026: revisão e exportação local
- Interface responsiva com visão geral, distribuição, fila, fontes,
  filtros, busca, paginação, totais opcionais na interface e painel de evidência.
- Comando review: demonstração sintética ou manifesto local previamente validado.
  Sessão em loopback com token aleatório, verificação de Host/Origin e CSP.
- Decisões separadas e histórico em memória ou SQLite privado, vinculado ao hash
  do manifesto; transação e conflito otimista, sem alterar resultado original.
- Exportação XLSX em sete abas com valores textuais exatos, referências, regras e
  decisões. Sem fórmulas/hiperlinks ativos; execução em worker thread, um por vez.
- Prévia HTML autônoma de demonstração, documentação e regressões; sem nova dependência.

Sem implantação, autenticação multiusuário, upload ou piloto remoto. O núcleo
já realiza conferências locais nos formatos tabulares suportados.

### Dias 5 e 6 — 29/12/2026: bancada e operação local
- Comando workbench, tela de prévia sem valores, confirmação e hashes de
  perfil/fontes, processo de preparação e comparação limitado e cancelável.
- Sessão local integrada à revisão/exportação dos dias anteriores,
  armazenamento privado dedicado, lock, retenção opt-in, retomada e limpeza.
- Novo comando runs, limites adicionais SQLite, testes de segurança/lifecycle
  e benchmark sintético CSV/XLSX. Documentação e gates do piloto.
- Sem upload remoto, autenticação multiusuário, deploy, ou dependência nova.

### Revisão dos Dias 5 e 6
- Corrige o aviso de retenção, vincula banco e prévia à execução, detecta
  histórico trocado e conserva o erro original quando falta espaço.
- Mantém limites locais mais restritivos, separa o erro de retenção de uma
  execução das demais e rejeita IDs vazios.
- Reforça a verificação do relatório baixado, acrescenta 13 regressões e
  documenta o plano de validação do Dia 7.
