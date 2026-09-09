# Orientações para trabalhar neste projeto

- Ao iniciar uma tarefa, leia [CONTEXTO_PROJETO.md](CONTEXTO_PROJETO.md) para
  recuperar decisões, estado atual e pendências. Consulte o README e o código
  para confirmar detalhes que possam ter mudado.
- Responda em português e explique decisões metodológicas e limitações com clareza.
- O usuário pediu uma estrutura simples, sem testes automatizados ou smoke tests.
  Use verificações manuais e Ruff quando pertinentes, sem recriar uma suíte.
- Mantenha coleta e processamento separados. Processamento grava em
  `data/processed` e preserva arquivos e manifesto de `data/raw`.
- Desenvolva a etapa solicitada. Telemetria processada, curvas e Machine Learning
  permanecem etapas futuras enquanto não forem solicitadas.
- Após mudanças relevantes, atualize `CONTEXTO_PROJETO.md` com decisões,
  resultados efetivamente verificados e pendências. Diferencie dados persistidos
  de conferências feitas somente em memória.

Estas orientações registram decisões anteriores; novas instruções explícitas
do usuário podem atualizá-las. Pendências documentadas não são ordens para
implementar novas etapas automaticamente.
