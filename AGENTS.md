# Orientações para trabalhar neste projeto

- Ao iniciar uma tarefa, leia [CONTEXTO_PROJETO.md](CONTEXTO_PROJETO.md) para
  recuperar decisões, estado atual e pendências. Consulte o `README_DETALHADO.md`
  (documentação técnica completa das etapas), o README e o código para confirmar
  detalhes que possam ter mudado. `CONTEXTO_PROJETO.md` e `README_DETALHADO.md` são
  arquivos locais, fora do Git.
- Responda em português e explique decisões metodológicas e limitações com clareza.
- O usuário pediu uma estrutura simples, sem testes automatizados ou smoke tests.
  Use verificações manuais e Ruff quando pertinentes, sem recriar uma suíte.
- Mantenha coleta e processamento separados. Processamento grava em
  `data/processed` e preserva arquivos e manifesto de `data/raw`.
- Desenvolva a etapa solicitada. Telemetria processada, curvas e Machine Learning
  permanecem etapas futuras enquanto não forem solicitadas.
- Após mudanças relevantes, atualize `CONTEXTO_PROJETO.md` com decisões,
  resultados efetivamente verificados e pendências. Diferencie dados persistidos
  de conferências feitas somente em memória. Detalhes técnicos das etapas vão para
  o `README_DETALHADO.md`; o `README.md` público só muda quando o uso, a estrutura
  ou os resultados principais do projeto mudam.
- A partir da Etapa 5.1, cada nova etapa de implementação deve incluir um notebook
  próprio de validação, com nome associado à etapa e dados reais processados.
  Inclua integridade, resultados concretos, visualizações pertinentes e limitações.
  O notebook deve ser documentado, reexecutável e independente da execução do
  pipeline: não modificar raw/processed, fazer coleta ou implementar o pipeline
  novamente. Execute-o quando houver suporte e registre impedimentos reais.
  Notebooks complementam a auditoria dos arquivos, sem substituí-la ou criar uma
  suíte de testes. Não são exigidos notebooks retroativos nesta convenção.
- Em visualizações e exemplos de notebooks, priorize os companheiros de equipe
  NOR–PIA, RUS–ANT e HAM–LEC, mostrando os dois pilotos do par quando houver
  dados utilizáveis. Use outros pilotos só quando o caso exigir.

Estas orientações registram decisões anteriores; novas instruções explícitas
do usuário podem atualizá-las. Pendências documentadas não são ordens para
implementar novas etapas automaticamente.
