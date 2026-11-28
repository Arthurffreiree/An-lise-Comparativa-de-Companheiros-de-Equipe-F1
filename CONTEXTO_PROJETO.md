# Contexto e histórico resumido — F1 Analysis

Última atualização: 2026-11-28.

Este arquivo conserva o contexto de trabalho do TCC para retomadas em outra
conversa. É um resumo de decisões e resultados, não uma transcrição integral
do chat. O [README](README.md) documenta o uso; o código define o comportamento
implementado. Confirme o estado dos arquivos antes de tratar números históricos
como resultados atuais.

## Ambiente exato registrado (2026-11-28)

**Pedido do usuário:** registrar as versões exatas das dependências, para sustentar
na Metodologia do artigo que a pipeline se reproduz com os mesmos dados, código,
versões e parâmetros. Antes, o `pyproject.toml` só tinha faixas e não havia lock.

**Persistido:** `requirements-lock.txt` na raiz.
- 72 pacotes com `==`, gerados com `pip freeze --exclude-editable` no `.venv` do
  projeto.
- Cabeçalho com a codificação UTF-8, a data e o ambiente: CPython 3.12.10 (64 bits),
  Windows 11, pip 25.0.1.
- Inclui os extras `dev`, `notebooks` e `ml`, e não inclui o próprio `f1-analysis`.
- A última instalação no `.venv` foi em 2026-11-13 (scikit-learn 1.9.1), pela data dos
  `dist-info`. Portanto o lock é o ambiente da reprodução byte a byte de 2026-11-16.
- Há dois pacotes remanescentes da antiga suíte de testes (`iniconfig` e `pluggy`,
  sem o pytest). Ficaram no lock porque fazem parte do ambiente real.

README: a seção Instalação tem o parágrafo "Ambiente exato", com o comando de
recriação, e a árvore ganhou o arquivo.

**Conferido fora do projeto, sem gravar nada:**
- num venv novo no scratchpad, `pip install -r requirements-lock.txt` levou 127 s;
- o pacote foi instalado a partir de uma cópia de `src/` e `pyproject.toml`, para não
  criar artefatos de build no repositório;
- `pip check` não acusou conflitos;
- o `pip freeze` do venv novo é igual ao lock nos 72 pacotes;
- as versões satisfazem todas as faixas do `pyproject.toml`, inclusive as dos extras.

**Não verificado:**
- a pipeline não foi reexecutada nesse venv novo;
- a instalação não foi testada em Linux nem em macOS.

Versionado no commit `Reproducibility: dependency lock and summary walkthrough notebook`.

## Redação do artigo do TCC (2026-11-24)

**Formato:** artigo científico no template da CESAR School (ABNT NBR 6022 e 6023),
escolhido pelo usuário. O arquivo fica fora do repositório, na pasta `G:\TCC\Artigo\`
(o `.docx` cujo nome termina em `- ARTIGO.docx`). O usuário pode editá-lo
diretamente; capítulos novos devem ser acrescentados ao arquivo existente, sem
regenerá-lo do zero.

**Feito:** capa (título, título em inglês, autor e orientador com notas de rodapé),
palavras-chave e Introdução completa (contexto, 1.1 Justificativa, 1.2 Problema,
1.3 Objetivos, 1.4 Estrutura). Resumo e Abstract ficam para o final. As seções 2 a 5
são só títulos com pendências destacadas em amarelo. O documento foi conferido no
Word renderizado em PDF: 6 páginas e 2 notas de rodapé.

**Decisões de redação:**
- **Título:** "Análise de padrões de pilotagem na Fórmula 1 por meio de telemetria e
  aprendizado de máquina", com o subtítulo "comparação entre companheiros de equipe
  na temporada de 2026".
- **Foco:** padrões de pilotagem, e não desempenho. O texto não afirma qual padrão
  produz voltas mais rápidas.
- **Objetivos específicos:** quatro, um para cada bloco implementado: pipeline até as
  Etapas 4.1 e 4.2; 5.1 a 6; 7A; 7B, incluindo as análises F e G.
- **Citações:** só as referências do projeto de pesquisa (AV2), usadas para as mesmas
  afirmações que o projeto fazia. Não se inventam fontes; quando faltar uma, a
  lacuna fica marcada para o usuário.

**Divergência em relação ao projeto AV2:** o projeto previa XGBoost, Bi-LSTM,
K-Means para perfis de piloto e comparação de modelos (OE2 a OE5). O trabalho
implementado usa K-Means para categorizar curvas e diferenças pareadas com regressão
logística. A introdução descreve o que foi feito; o usuário deve alinhar a mudança
com o orientador.

**Revisão 1 (2026-11-28),** aplicada no próprio .docx com o Word, depois que o usuário
revisou e fechou o arquivo. O usuário não tinha salvo edições; há um backup só no
scratchpad, que é temporário. Mudanças:
- **Citações:** padrão NBR 10520:2023, o mesmo do template, com maiúsculas e minúsculas
  dentro dos parênteses, como (Wang; Xi, 2016); siglas continuam em caixa alta, como
  (AWS, 2025). Nas referências, os sobrenomes seguem em caixa alta (NBR 6023).
- **Dados:** "acesso aberto" virou "ferramentas de código aberto e os dados que a
  categoria disponibiliza ao público". A coleta de 2026 exige F1 TV Access desde o
  FastF1 3.9.0, e isso deve entrar na Metodologia.
- **Literatura:** "a telemetria pública aparece principalmente em estratégia" virou "o
  único trabalho levantado que usa a telemetria pública trata de estratégia", porque
  só Sasikumar, Leema e Balakrishnan (2025) a usam. Se a busca bibliográfica
  encontrar outros trabalhos, essa frase e a da Justificativa precisam mudar.
- **Código:** o usuário vai tornar público o repositório GitHub (remote `origin`). A
  Justificativa diz "com o código-fonte publicado", e o link entra na Metodologia.
- **Forma:** o último parágrafo da introdução foi dividido em recorte/foco e método;
  *pipeline*, *ranking* e *push laps* ficaram em itálico; "K-Means" ganhou hífen
  inseparável.
- **Título:** mantido; a versão curta sugerida não foi adotada.
- **Conferência:** cada substituição foi contada (todas com o número esperado), e o PDF
  renderizado foi lido: 6 páginas e 2 notas.

**Revisão 2 (2026-11-28),** feita a partir de uma revisão externa colada pelo usuário.
Cada fonte foi conferida antes de entrar no texto:
- **Trabalhos relacionados:** um parágrafo novo na introdução, e a Justificativa foi
  reescrita.
  - Taylor e Secco (2026): o registro HIRA confirma FastF1, temporada de 2023, 3 a 5
    grupos de pilotos, métricas relativas ao companheiro para atenuar o carro e o
    limite do predomínio do carro. O artigo está aceito no International Journal of
    Modelling and Optimization, ainda sem volume nem DOI ("No prelo").
  - Ceola (2025): tese de laurea magistrale em Scienze Statistiche, Pádua. Autor e
    título vêm da listagem do repositório. O registro deu 403, e o ano diverge entre
    2024 e 2025, por isso está destacado em amarelo para o usuário confirmar. O texto
    não afirma que Ceola usou telemetria pública.
  - Como Taylor e Secco já usam métricas intrapar, o texto não diz que comparar
    companheiros é inédito. A diferença declarada é a comparação direta nos mesmos
    complexos, com intervenção nos pedais, validação supervisionada e incerteza
    temporal.
- **Números da literatura, conferidos nas fontes:**
  - 88% (Van Kesteren e Bergkamp): é a "variance in race results … explained by the
    constructor", no resumo publicado, com posições de chegada de 160 corridas entre
    2014 e 2021.
  - 15%, 20% e 30–40% (Rockerbie e Easton): estão na conclusão do working paper MPRA,
    p. 26, como "race outcomes (rank finishes)", temporadas de 2012 a 2019. O resumo
    não traz os números, e a versão publicada não foi lida.
- **Classificação:** a frase "sem a gestão de pneus" foi trocada por "reduz a influência
  de fatores estratégicos…, embora persistam diferenças de pneus e de condições de
  pista".
- **Código:** a Justificativa diz que o código "será disponibilizado em repositório
  público" e só deve passar para o presente, com link, quando o repositório estiver
  público.
- **Estrutura:** a Estrutura do Artigo e o esqueleto da Seção 2 incluem os estudos sobre
  estilos de pilotagem (2.3).
- **Conferência:** contagens por substituição e PDF renderizado lido; 7 páginas.

**Revisão 3 (2026-11-28),** a partir de outra revisão externa colada pelo usuário. O
usuário informou um **limite de 30 páginas** para o artigo; a meta é manter a introdução
em cerca de 4 páginas.
- **Taylor e Secco:** já publicado, conferido em ijmo.org. A referência agora é v. 16,
  n. 2, p. 34-45, 2026, DOI 10.7763/IJMO.2026.V16.881, com o nome da revista com
  "Modeling". O "No prelo" da revisão 2 vinha do registro HIRA, que estava
  desatualizado.
- **88%:** o texto usa agora a definição da seção 4.4 do artigo: os efeitos do
  construtor respondem por cerca de 88% da variância modelada dos resultados de
  corrida, com intervalo de credibilidade de 89% de 77,5% a 94,5%.
- **Complexos:** passaram a ser descritos como unidade operacional, isto é, uma curva
  isolada ou uma sequência sem acelerador pleno sustentado entre as curvas, delimitada
  por consenso entre os pilotos. A explicação detalhada fica para o Desenvolvimento.
- **Espaço:** a descrição do pipeline e a Estrutura do Artigo foram encurtadas. A
  introdução passou de 4,48 para 4,25 páginas, medidas com o Word do título
  "1 Introdução" ao fim da 1.4; o documento tem 7 páginas.
- **Conferência:** contagens por substituição e PDF lido.

**Metodologia (seção 3), redigida em 2026-11-28.** A parte 1 (capa e introdução) foi
dada como encerrada pelo usuário. A seção tem 2,32 páginas, medidas com o Word, e o
documento passou para 9 páginas.
- **3.1 Classificação:**
  - aplicada e quantitativa, segundo Prodanov e Freitas (2013);
  - descritiva e exploratória, segundo Gil (2017). É declarada não explicativa,
    porque os resultados são associativos;
  - nos procedimentos, bibliográfica e *ex post facto*, segundo Gil (2017).
  - O AV2 dizia "experimental"; isso mudou porque nenhuma variável é manipulada.
  - As duas referências vêm da lista do AV2 e são citadas sem citação direta, ou
    seja, sem número de página.
- **3.2 Dados e recorte:**
  - FastF1 3.9.2, com assinatura F1 TV Access;
  - 20 etapas até novembro de 2026, das quais três ficaram fora (Madri e Kuala Lumpur
    sem marcadores; São Paulo molhada), restando 17 circuitos;
  - voltas lançadas pelo critério de 102% do melhor tempo do piloto no segmento,
    declarado como "adotado, sem otimização". Não há teste de sensibilidade desse
    limiar, o que é candidato a limitação na Conclusão;
  - 1.567 voltas, 17.054 passagens, 189 complexos e 11 pares (com pelo menos 20
    complexos e 5 etapas em comum).
- **3.3 Procedimentos:**
  - quatro fases (alíneas a–d), uma por objetivo específico;
  - observação = mediana de pelo menos 2 passagens, relativa à mediana de pelo menos
    5 outros pilotos, sem o par;
  - a etapa é a unidade de reamostragem: bootstrap de 2.000 por etapa, validação
    deixando uma etapa de fora, AUC contra 1.000 permutações em blocos por etapa e
    Holm a 5%;
  - os resultados são interpretados como associações;
  - reprodutibilidade: os 301 arquivos de dados idênticos byte a byte com os mesmos
    dados, código, parâmetros e versões (`requirements-lock.txt`), sem a coleta;
  - link do repositório em amarelo.
- **Vocabulário:** no artigo, "etapa" designa a etapa do campeonato (round) e "fase"
  designa as fases da pipeline.
- **Conferência:** contagens por substituição, itálicos conferidos por busca e PDF
  renderizado lido. Backup anterior só no scratchpad.

Pendências (não são ordens):
- confirmar o título e os objetivos com o orientador;
- confirmar a titulação do orientador na nota 2;
- confirmar o ano da tese de Ceola no registro de Pádua e remover o destaque;
- inserir o link do repositório público na 3.3 e passar para o presente a frase da
  Justificativa;
- **resolvido em 2026-11-28 (revisão 4):** Rockerbie e Easton agora cita o working
  paper que foi lido.
  - O PDF enviado pelo usuário era a versão MPRA, não a da Applied Economics.
  - Por decisão do usuário, o artigo cita essa versão: "Rockerbie e Easton (2021)", com
    a referência "Munich: MPRA, 2021. (MPRA Paper, n. 109053)".
  - Os números conferem com a p. 24 (cerca de 15% e 20%; 30% a 40%), a p. 17 e a
    Tabela 6 (médias de 13,73%, 20,66% e 33,75%).
  - A versão publicada (2022, com FGLS) não foi lida;
- quando o repositório for público, trocar "será disponibilizado" pelo presente e pôr o
  link na Metodologia;
- **Metodologia: condições da reprodutibilidade.** Atendido na 3.3 em 2026-11-28; o
  registro fica como referência. Pedido do usuário em 2026-11-28; a introdução fica
  como está. A frase "reexecutado a partir dos dados brutos com
  resultados idênticos" precisa da ressalva de que isso vale com os mesmos dados,
  código, versões de dependências e parâmetros. O que foi verificado (notebook
  didático, 2026-11-16):
  - os 301 arquivos de dados (Parquets e o modelo joblib da 7A) ficaram idênticos byte
    a byte;
  - os 158 recibos têm o mesmo `output_sha256` e diferem só em `generated_at` e nos
    hashes que dependem dele;
  - a 7B dá os mesmos resultados com 1 e com 16 processos, com sementes fixas por
    análise;
  - a coleta não foi reexecutada (exige credenciais F1 TV e rede); a reprodução parte
    dos dados brutos salvos;
  - as versões exatas estão em `requirements-lock.txt` (seção "Ambiente exato
    registrado"), e a Metodologia pode citá-lo;
- discutir na Fundamentação as diferenças metodológicas em relação a Ceola e a Taylor
  e Secco. Os trabalhos relacionados (5, com o status de conferência de cada um)
  estão em `G:\TCC\Artigo\trabalhos_relacionados.md`. Pisa (2025?) e Silva (2023)
  ainda não foram conferidos e não estão no artigo;
- redigir a Fundamentação Teórica (subseções sugeridas no documento);
- avaliar se o artigo precisa da declaração de uso de IA, como a do projeto AV2.

## Notebook didático da pipeline completa (2026-11-16)

**Pedido do usuário:** um notebook separado que execute toda a pipeline, passo a passo,
explicando as variáveis criadas, as validações e todos os termos, especialmente de
estatística e ML, com visualizações e legendas. Isso atualiza, para este notebook, a
convenção de notebooks independentes da execução do pipeline. Nenhum código do pacote
mudou.

- **Arquivo:** `notebooks/full_pipeline_walkthrough.ipynb` (144 células, 66 de código,
  28 figuras), gerado por um script no scratchpad e executado.
- **Como roda:**
  - copia `data/raw` para `<TEMP>/f1_analysis_pipeline_walkthrough`;
  - chama as funções do pacote com `Settings` apontando para a cópia, da preparação
    das voltas até a 7B;
  - compara cada produto com o do projeto;
  - apaga a cópia no fim.
  - A coleta não é executada (credenciais e rede).
- **Conteúdo por etapa:** explicação, execução, dicionário de colunas com exemplo,
  validações e figura com legenda. Os exemplos usam NOR e PIA na Austrália (volta 25
  do Q3, complexo T3–T4). A 7A e a 7B são refeitas em memória com as funções do
  pacote e conferidas contra os produtos: referência sem o par, bootstrap, validação
  por round, ROC e limiares (tabela de 0,3 a 0,7), permutação em blocos, Holm, C a G.
  Termina com glossário e limitações.

Verificado nesta execução (2026-11-16, 10,3 minutos, sem erros):
- os 301 arquivos de dados da cópia (Parquets e o modelo joblib da 7A) são idênticos
  byte a byte aos do projeto;
- os 158 recibos têm o mesmo `output_sha256`; diferem só em `generated_at` e nos
  hashes de recibos e fingerprints que dependem dele, além de mensagens de erro com o
  caminho da cópia nos rounds 14 e 16;
- todas as conferências do notebook deram `True`;
- raw e processed do projeto ficaram inalterados (hash e mtime), e a cópia foi
  removida;
- não há caminhos pessoais nas saídas;
- Ruff aprovado.

**Comportamento observado, sem correção (não pedida):** em Madri (14) e Kuala Lumpur
(16), a 5.1 termina com `FileNotFoundError` (circuito ausente) e a 5.4 com
`KeyError(('NOR', 3))`, porque procura a auditoria por volta da 5.3A, inexistente sem
circuito. A CLI registra e segue; o projeto também não tem saída da 5.4 nesses rounds,
e a Etapa 6 grava produto vazio `partial`. Tornar a 5.4 tolerante a esse caso fica
como pendência possível.

README atualizado (árvore e seção própria). Versionado pelo usuário no commit
`full pipeline notebook`.

**Versão resumida (2026-11-17),** a pedido do usuário: um notebook mais curto, sem
glossário, com:
- a visualização do consenso das fronteiras da Austrália refeita (marcadores agrupados,
  mais votos unir/separar/abstenção por fronteira e indicação de fronteira usada);
- exemplos concretos de dados inválidos ou limitados;
- as famílias de status da disponibilidade das features explicadas;
- a definição do início da intervenção detalhada.

- **Arquivo:** `notebooks/pipeline_walkthrough_summary.ipynb` (63 células, 27 de
  código, 13 figuras). Roda a mesma pipeline na cópia temporária
  `<TEMP>/f1_analysis_pipeline_summary`.
- **Exemplos de dados verificados:**
  - **volta anulada:** NOR, Monza, volta 2 (limite de pista na curva 1);
  - **bandeira amarela:** NOR, Hungria, volta 6;
  - **pista molhada:** São Paulo;
  - **canais congelados:** RUS, Austrália, volta 13. A 322–325 km/h, o RPM fica parado
    em 11.033 e depois em 11.182, o freio aparece ligado com acelerador a 100% e uma
    amostra marca 104%. Os eventos de freio 4 e 5 recebem `frozen_car_channels` e
    ficam `unassigned` (`excluded_event`) na 5.4;
  - **gap:** NOR, Spa, volta 5. A última amostra com freio é em 5,358 s e a seguinte
    em 6,477 s; o episódio fica `incomplete` (`off:data_gap`);
  - **âncora distante:** COL, Hungria, volta 2, T5, a 932 m (`ambiguous`);
  - **passagem insuficiente:** NOR, Austrália, volta 25, P 8 (`car_data_gap`).
- **Início da intervenção:** `InterventionStartOffsetSeconds` é a primeira amostra com
  freio ou acelerador abaixo de 95% menos o instante da primeira âncora do registro;
  não é relativo ao tempo de volta.
  - NOR na T3: começou entre 12,673 e 12,953 s da volta, pelo acelerador; o freio
    entrou entre 13,153 e 13,393 s; a âncora é 15,932 s. Resultado: −3,259 a −2,979 s,
    ponto médio −3,119 s.
  - PIA: −3,520 s.
- **Famílias de status das features (classificação feita no notebook):**
  - `no_assigned_minimum` conta como "não se aplica" só em passagens sem intervenção
    ou cedidas ao vizinho (4.562); nas demais, como indisponível (1.034);
  - `shared_with_neighbor` conta como "não se aplica".
- **Execução:** sem erros, todos os arquivos de dados idênticos ao projeto, projeto
  inalterado e cópia removida; Ruff aprovado. Versionado no commit
  `Reproducibility: dependency lock and summary walkthrough notebook`.

## Etapa 7B — comparação entre companheiros de equipe, concluída (2026-11-13)

**Decisão do usuário:** a 7B não usa GMM, que não era obrigatório no TCC. A
proposta do GPT (GMM global sobre medianas piloto × complexo) foi revista com
testes em memória, sem gravar nada no projeto:
- **GMM nas 2.276 observações piloto × complexo**, com features relativas à
  mediana do complexo:
  - BIC de 19.233, 18.145, 18.083, 18.124 e 18.074 para k de 1 a 5;
  - os componentes tinham médias perto de zero e só separavam dispersão e cauda
    (curtose de 6,4 no início e 9,4 na recuperação);
  - ARI de 0,22 a 0,28 entre sementes;
  - num controle com dados t de Student de mesmo tamanho, o BIC também escolheu
    k=4.
- **GMM em 73 perfis piloto × categoria:** o BIC escolheu k=1.
- **Sinal de piloto:** existe e é persistente entre rounds pares e ímpares
  (correlação de 0,71 a 0,92 nesse teste).

O desenho adotado foi o prompt da 7B escrito nesta conversa, com três pontos
metodológicos do GPT incorporados:
- referência sem o par, com o scaler ajustado só no treino;
- permutação em blocos por round, com retreino, e correção de Holm;
- interpretação associativa.

**Erro corrigido:** a primeira permutação em memória embaralhou os rótulos linha a
linha, sem retreinar o modelo, e deu p-valores otimistas. O teste refeito mostrou
que o acaso já alcança AUC de cerca de 0,6 com essa estrutura de dados.

Código (algoritmo e schema na versão 1):
- **Pacote:** `src/f1_analysis/ml/teammate_comparison/` (parameters, schema,
  dataset, analysis, pipeline, cli), mais `scripts/compare_teammates.py`.
- **Passagens válidas:** com freio, com as três features e nas categorias de
  baixa a média-alta.
- **Observação:** mediana de pelo menos 2 passagens por piloto × registro.
- **Referência:** mediana de pelo menos 5 outros pilotos, sem o par.
- **Pares:** por round, pela coluna `Team`.
  - Analisados com pelo menos 20 registros e 5 rounds em comum.
  - Prioritários com orientação fixa (NOR–PIA, RUS–ANT, HAM–LEC); os demais em
    ordem alfabética.
- **Análises:**
  - A: diferença pareada, com IC por bootstrap de rounds (2.000 reamostragens);
  - B: regressão logística com validação deixando um round de fora, AUC,
    permutação em blocos por round (1.000) e Holm por escopo;
  - C: freio × alívio, em todas as categorias, inclusive a alta;
  - D: R² de ANOVA (equipe e piloto) e correlação entre rounds pares e ímpares;
  - E: sensibilidade sem os rounds 2 e 3 (Xangai e Suzuka) e só com o Q1;
  - F (acrescentada a pedido do usuário, para o K-Means servir além de descrever
    as curvas), só no escopo principal:
    - F1, heterogeneidade: amplitude das medianas de A − B entre as categorias
      com pelo menos 10 registros, com nulo embaralhando a categoria dentro de
      cada round e Holm entre os 33 testes de pares × features;
    - F2, transferência: AUC na categoria com o modelo treinado com todas as
      categorias e sem ela, com permutação em blocos por round e Holm entre os 33
      testes de pares × categorias.
- **Execução:**
  - sementes por análise via crc32 do rótulo;
  - permutações sorteadas antes e rodadas em paralelo com joblib (`--n-jobs`, fora
    do fingerprint);
  - a 7B confere o recibo e o produto da 7A, a implementação atual da 7A e as
    saídas da Etapa 6 como a 7A as consumiu; qualquer divergência gera `partial`
    com produtos vazios.

Persistido em `data/processed/teammate_comparison/season=2026/Q/`:
- **Produtos:** seis Parquets (4.940 observações, 640 diferenças, 42 linhas de
  classificador, 812 de freio × alívio, 33 de heterogeneidade e 44 de
  transferência), mais `processing.json`.
- **Pares:** 11 analisados (um por equipe), com 63 a 107 registros. BEA–HIR,
  LIN–TSU e LAW–VER ficam fora, com 1 ou 2 rounds cada.
- **Contexto:** correlação entre rounds pares e ímpares de 0,92 (início), 0,86
  (frenagem) e 0,93 (recuperação), em 22 pilotos. R² da equipe de 0,13 a 0,18 e do
  piloto de 0,18 a 0,21.
- **Classificador, escopo principal:** 10 dos 11 pares com Holm abaixo de 0,05.
  - AUC: COL–GAS 0,777, BOT–PER 0,741, RUS–ANT 0,722, NOR–PIA 0,718, HAD–VER
    0,708, LAW–LIN 0,679, BEA–OCO 0,658, BOR–HUL 0,634, ALB–SAI 0,621, HAM–LEC
    0,605 e ALO–STR 0,534 (p de 0,293).
  - O p95 nulo fica entre 0,58 e 0,64.
- **Diferenças pareadas dos pares prioritários** (A − B, com IC de 95%):
  - **NOR–PIA:**
    - recuperação de −0,135 s (−0,211 a −0,090), com a de NOR mais curta em 75% dos
      registros;
    - frenagem de −0,100 s (−0,180 a 0,001), e −0,161 s na baixa.
  - **RUS–ANT:**
    - recuperação de −0,170 s (−0,281 a −0,121), em 77% dos registros;
    - frenagem de +0,089 s (0,014 a 0,150).
  - **HAM–LEC:**
    - frenagem de +0,249 s na baixa (0,040 a 0,328);
    - recuperação de −0,080 s no total (−0,165 a −0,010), com −0,230 na média e
      +0,065 na baixa.
- **Freio × alívio:** 12 registros com diferença de pelo menos 50 pontos.
  Exemplos: NOR–PIA na Austrália T9/T10 (1 de 7 contra 7 de 7) e em Suzuka T3–T7
  (0 de 3 contra 4 de 4).
- **Sensibilidade:**
  - sem Xangai e Suzuka, 8 pares significativos e AUCs com variação de no máximo
    0,06;
  - só com o Q1, 3 pares significativos (COL–GAS, BOT–PER, BEA–OCO) e HAD–VER sem
    dados;
  - o sentido das diferenças dos pares prioritários se mantém nos três escopos.
- **Dependência da categoria (F):**
  - F1: 7 de 33 testes com p nominal abaixo de 0,05 (5 de frenagem, 2 de
    recuperação, nenhum de início). Só HAM–LEC na frenagem resiste a Holm (0,033):
    +0,249, +0,141 e −0,050 s na baixa, média-baixa e média. A recuperação é
    estável na maioria dos pares.
  - F2: em 25 de 33 casos, |AUC com todas − AUC sem a categoria| ≤ 0,03 (mediana
    da queda de −0,002). Exceções: HAM–LEC (0,068 na baixa e 0,059 na média) e
    ALO–STR na média (0,122, par indistinguível). O AUC sem a categoria passa do
    p95 nulo em 24 casos, mas com Holm só COL–GAS (baixa e média) fica abaixo de
    0,05.

Conferências não persistidas (scripts e cópia no scratchpad):
- **Recontagem independente** dos três pares prioritários, sem `f1_analysis`.
  Bateram exatamente:
  - registros, valores relativos, medianas e porcentagens;
  - diferenças por categoria;
  - AUC (com validação própria e AUC por Mann-Whitney);
  - taxa de freio na Austrália T9/T10;
  - amplitude de F1 e AUCs de F2 dos pares prioritários e de ALB–SAI.
- **Diferença em relação ao teste exploratório de F:** o teste anterior tirava a
  média-alta do treino; o pacote a mantém, como no classificador principal. Para
  ALB–SAI, isso muda o AUC sem a média-baixa de 0,51 para 0,67, o que mostra que
  esse resultado é frágil. Nos outros pares, a diferença é pequena.
- **Cópia:**
  - resultados idênticos com 1 e 16 processos (com 50 permutações e, depois de F,
    com 30);
  - execução completa em cerca de 1,5 minuto antes de F e de 3m47s com F;
  - acrescentar F não mudou nenhum byte dos quatro produtos anteriores;
  - reexecução com skip;
  - `partial` com produtos vazios para saída da Etapa 6 alterada, recibo da Etapa
    6 alterado e produto da 7A alterado (este repetido depois de F, com os seis
    produtos vazios);
  - cada restauração voltou aos mesmos arquivos.
- **Dados reais:**
  - Parquets idênticos aos da cópia;
  - reexecução com skip;
  - nada fora de `teammate_comparison` mudou.
- **Ruff:** aprovado.

**Notebook:** `notebooks/step_7b_teammate_comparison.ipynb` (10 células de código,
5 figuras), executado sem erros e preservando raw/processed. Ele contém:
- integridade e consistência interna (medianas recalculadas das observações e Holm
  conferido);
- cobertura e contexto;
- gráfico de intervalos dos pares prioritários por categoria;
- histogramas da recuperação por registro;
- AUC contra o p95 nulo e coeficientes;
- dependência da categoria: medianas por categoria (F1) e AUC com e sem a
  categoria no treino (F2);
- freio × alívio;
- sensibilidades e conclusões.

Limitações:
- os resultados são associativos: acerto, pneus e seleção de voltas não são
  controlados;
- as diferenças (0,03–0,17 s) são menores que a incerteza de uma passagem isolada
  (0,28–0,64 s);
- a referência usa outros pilotos do mesmo circuito;
- A e B usam só passagens com freio, e a média-alta não tem dados para os pares
  prioritários;
- não há relação com o tempo de volta;
- F1 e F2 têm pouco poder por categoria (12 a 42 registros), e a transferência de
  ALB–SAI depende de 7 registros de média-alta.

Pendências (não são ordens):
- redação dos resultados no TCC;
- relacionar as diferenças com o desempenho, que é o objetivo secundário de
  previsão entre companheiros;
- Xangai como complementar, já coberto pela sensibilidade.

README atualizado (introdução, árvore, dependências, seção da 7B e nota na 7A).
Versionado no commit `7B: teammate comparison with paired differences and classifier`.

**Revisão de redação (2026-11-14),** a partir de uma revisão do GPT, sem mudar código nem dados:
- **Recuperação:** `RecoveryTimeSeconds` é o `TimeToFullThrottle` da 4.2, isto é, a duração da
  reaplicação do acelerador até o pleno. Frases como "NOR volta ao acelerador 0,14 s antes"
  estavam erradas e viraram "a recuperação de NOR é 0,14 s mais curta".
- **F2:** AUC estável não prova equivalência. Dos 25 casos com queda de no máximo 0,03, 21
  seguem acima do p95 nulo sem a categoria; em 10 combinações de par e categoria, nem o
  modelo com todas as categorias passa do nulo.
- **Carro:** a comparação entre companheiros reduz a influência do que a equipe compartilha,
  sem eliminar acerto, pneus e condições. A diferença entre os R² de piloto e de equipe não
  é uma parcela causada só pelo piloto.
- **Q1:** a sensibilidade sugere que as diferenças não dependem só da combinação de
  sessões, sem descartar a evolução da pista.
- Notebook reexecutado; README atualizado. Versionado no commit `7B: wording review of results`.

**Análise G — robustez à incerteza temporal (2026-11-14),** a pedido do usuário:
- **Código:** `uncertainty.py`, mais `uncertainty_draws = 200` nos parâmetros. Os limites
  `...MinSeconds`/`...MaxSeconds` passaram a ser lidos da Etapa 6. O ponto médio de cada
  feature é exatamente a média desses limites, e todo valor tem os dois limites.
- **Produto novo:** `bracket_robustness.parquet` (154 linhas).
- **Cenários:**
  - uniform: 200 sorteios, diferenças e classificador comparado ao p95 nulo de B;
  - both_min e both_max;
  - extreme_low e extreme_high, que dão os limites exatos da diferença pareada, sem
    classificador.
- **Desenho corrigido durante a validação:** a primeira versão tinha um cenário adversarial com
  classificador. Empurrar A e B para limites opostos desloca a diferença em cerca de uma
  largura de intervalo, inverte o sinal e gera AUC de cerca de 0,98, que é artificial. Ele foi
  trocado pelos limites extremos, sem classificador.
- **Resultados persistidos:**
  - **uniform:** as 15 diferenças com IC excluindo zero mantêm o sinal em pelo menos 95% dos
    sorteios, e 14 seguem sem zero no intervalo dos sorteios (a exceção é ALO–STR na
    recuperação);
  - **classificador:** acima do p95 nulo em 100% dos sorteios para NOR–PIA, RUS–ANT, COL–GAS
    e BOT–PER; 96% para LAW–LIN; 86% para HAD–VER; 79–81% para ALB–SAI, BEA–OCO e
    BOR–HUL; 74% para HAM–LEC; 2% para ALO–STR;
  - **viés comum:** mesmo sinal em 33 de 33 diferenças (mínimo) e em 29 de 33 (máximo); as 4
    trocas são de diferenças entre −0,02 e 0,00 s;
  - **pior caso:** o intervalo extremo contém zero nas 33 diferenças (largura mediana de 1,14
    s).
- **Interpretação:** os resultados resistem a erros aleatórios e a vieses comuns, mas
  pressupõem que os erros não são sistematicamente opostos entre companheiros. Não há
  mecanismo conhecido para isso, porque a telemetria tem a mesma origem para todos os carros.
- **Conferências:**
  - resultados idênticos com 1 e 16 processos;
  - os seis produtos anteriores ficaram idênticos byte a byte;
  - projeto idêntico à cópia, com skip na reexecução e nada fora de `teammate_comparison`
    alterado;
  - execução completa em cerca de 3m50s;
  - recontagem independente: medianas dos cenários determinísticos exatas e cenário uniforme
    com sorteios próprios muito próximo (por exemplo, AUC de NOR–PIA 0,688 contra 0,692);
  - Ruff aprovado.
- **Notebook:** seção 10 nova, com tabelas e 2 figuras (11 células de código e 7 figuras no
  total). As conclusões ganharam o item sobre incerteza de medição.
- README atualizado. Versionado no commit `7B: robustness to sampling intervals (analysis G)`.

## Etapa 7A versão 2 — 17 circuitos e k=5 (2026-11-13)

Pedido do usuário: implementar o prompt do GPT "Atualização da Etapa 7A — K-Means
com os circuitos elegíveis da temporada 2026" com os ajustes A–F da revisão, mas
com **k=5 como principal** no lugar de k=3, e documentar num notebook por que k=5
e não k=3. O prompt pedia para não fazer commit e não iniciar a 7B.

Código (algoritmo versão 2; o schema do Parquet continua na versão 1):
- **`parameters.py`:** `ALGORITHM_VERSION = "2"` e `n_clusters = 5` por padrão.
- **`pipeline.py`:**
  - `_load_round` confere toda a cadeia (recibo e saída da Etapa 6, recibo 5.3B,
    `corner_complexes` e recibo da 5.3A, este novo) antes de olhar o status. Ele
    devolve `available`, `no_contribution` (com motivo) ou
    `unavailable_or_stale`.
  - `_missing_contribution` só aceita dois motivos:
    - `no_circuit_markers`: Etapa 6 sem `success`, 5.3A com
      `circuit_unavailable`, sem hash do circuito, arquivo bruto do circuito
      ainda ausente, e 5.3A e Etapa 6 vazias;
    - `no_push_laps`: Etapa 6 em `success`, 5.3A com `selected_laps = 0`, e as
      duas vazias.

    Qualquer outro caso continua `unavailable_or_stale` e gera `partial`, sem
    treino e sem modelo.
  - Mudança de comportamento: um round `success` vazio, mas com voltas
    selecionadas, agora bloqueia o treino. Antes, passava como `available` com 0
    registros.
  - O recibo ganhou `rounds_without_contribution`. `source_limitations` agora só
    lista as fontes que bloqueiam, e a metodologia descreve a regra dos rounds e
    a justificativa de k=5. Os recibos dos rounds sem contribuição entram no
    fingerprint.

Persistido em `data/processed/corner_categories/season=2026/Q/`, substituindo o
modelo de 4 circuitos. A cópia da v1 ficou só no scratchpad, que é temporário.
- **Recibo:** `success`, 189 registros e 188 classificados. Só Mônaco T5–T8 fica
  `insufficient_data`, com 4 pilotos e 9 passagens.
- **Hashes:** Parquet `9a30f1ec…`, modelo `8e6a17bd…`.
- **Rounds sem contribuição:** 14 e 16 (`no_circuit_markers`) e 20
  (`no_push_laps`).
- **Avaliação de k** (scikit-learn):

  | k | Silhouette | Inércia | Tamanhos | Limites (km/h) |
  | --- | ---: | ---: | --- | --- |
  | 2 | 0,674 | 224.281 | 95/93 | 183 |
  | 3 | 0,609 | 108.531 | 84/50/54 | 156/240 |
  | 4 | 0,563 | 66.904 | 71/32/48/37 | 133/197/260 |
  | 5 (escolhido) | 0,565 | 40.021 | 43/41/34/44/26 | 109/160/219/273 |

- **Categorias com k=5** (complexos/grupos/passagens):

  | Categoria | Centroide | Registros | Faixa | Composição |
  | --- | ---: | ---: | --- | --- |
  | baixa | 88 km/h | 43 | 66–108 | 26/17/0 |
  | média-baixa | 129 km/h | 41 | 110–155 | 27/14/0 |
  | média | 190 km/h | 34 | 160–217 | 18/8/8 |
  | média-alta | 247 km/h | 44 | 224–271 | 10/3/31 |
  | alta | 299 km/h | 26 | 276–342 | 1/0/25 |

- **Fronteira:** 32 registros perto dela (17%), de 6 a 10 por limite.

Conferências não persistidas (scripts e cópia no scratchpad):
- **Recontagem independente.** Sem `f1_analysis` nem o scikit-learn, com o ótimo
  exato do K-Means 1D por programação dinâmica.
  - k=5, k=2 e k=4 bateram em tudo: inércia, silhouette, tamanhos, centroides,
    limites, categorias, IQR, `NearBoundary` e categoria × `RowType`.
  - **Em k=3, o scikit-learn parou num ótimo local.** A partição dele é 84/50/54
    e a ótima é 84/49/55; a inércia fica 0,01% acima. A diferença é Melbourne T5
    (240 km/h), sobre o limite superior: 240,27 km/h no scikit-learn e 239,56 no
    ótimo.
- **Cópia:**
  - a primeira execução deu `success`, com os três rounds sem contribuição;
  - sem mudança, fez skip, e `--force` gerou os mesmos arquivos;
  - geraram `partial`, sem modelo: um arquivo de circuito criado para Madri, o
    recibo 5.3A de Interlagos alterado, `success` forjado na Etapa 6 de Kuala
    Lumpur e o hash de saída dela divergente;
  - a restauração voltou aos arquivos idênticos;
  - `--n-clusters 3` regenerou, e o padrão restaurou o k=5;
  - um espaço acrescentado ao recibo de Kuala Lumpur mudou o fingerprint e
    retreinou com resultado idêntico, o que é correto, porque o conteúdo não
    mudou.
- **Dados reais:**
  - o retreino gerou Parquet e modelo idênticos aos da cópia;
  - rodar de novo fez skip;
  - só `corner_categories` mudou em `data/`.
- **Versão 1:** reconstruída em memória com as funções do pacote (rounds 1, 3,
  13 e 18, k=3), ela reproduziu o produto da v1 guardado antes do retreino. Os 43
  registros têm as mesmas velocidades, categorias, `ClusterId` e
  `NearBoundary`, e a avaliação de k = 2 a 5 é idêntica.
- **Ruff:** aprovado (o único aviso de formatação é o bloco antigo do README).

Notebooks (executados sem erros; raw/processed preservados):
- **Novo: `notebooks/step_7a_k5_vs_k3.ipynb`** (9 células de código, 4 figuras),
  que documenta a escolha. Ele lê o produto persistido, reproduz a avaliação do
  recibo e monta k=3 em memória com `evaluate` e `classify`.
  - **Distribuição contínua:** o maior vazio entre 100 e 300 km/h tem 8,8 km/h, e
    o antigo vazio de 127–150 km/h tem 15 registros.
  - **Bootstrap pareado** (as mesmas 300 reamostragens, semente 7):

    | Medida | k=3 | k=5 |
    | --- | ---: | ---: |
    | ARI mediano | 0,96 | 0,91 |
    | ARI p10 | 0,68 | 0,68 |
    | Registros que mudam (mediana/p90) | 3/27 | 7/29 |
    | Desvio dos limites (km/h) | 7,6 e 9,4 | 5,6–7,6 |

  - **Retirada de um circuito:** o máximo é 17 em k=3 (Silverstone) e 11 em k=5
    (Miami; Spa muda 10).
  - **Utilidade para a 7B:**
    - com k=5, quatro categorias têm de 921 a 3.263 passagens com intervenção, e
      a alta tem 63, em 4 registros;
    - com k=3, a alta tem 337, em 15 registros;
    - nos pares prioritários, cada piloto tem de 43 a 212 passagens em cada uma
      das quatro primeiras categorias de k=5, e de 0 a 4 na alta.
  - **Fronteira:** 16 registros perto dela em k=3, contra 32 em k=5.
- **Reescrito: `notebooks/step_7a_kmeans_corner_categories.ipynb`** (12 células
  de código, 4 figuras), que valida a versão 2:
  - integridade, com a prova dos rounds sem contribuição refeita a partir dos
    recibos;
  - dataset, distribuição, partições, categorias, circuitos e fronteira;
  - robustez: a agregação alternativa muda no máximo 4,5 km/h e nenhuma
    categoria; nenhum circuito passa de 16% numa categoria, exceto Silverstone,
    com 23% da alta;
  - comparação com a v1, reconstruída em memória: da alta, 13 registros vão para
    a média-alta e 4 ficam na alta;
  - preparação para a 7B, com figura dos pares prioritários. ANT tem menos
    passagens que RUS na baixa e na média-baixa (320 contra 394), e 40 dessas 74
    vêm de Baku.
- **Corrigido: `notebooks/season_2026/season_2026_step_7a_kmeans_all_circuits.ipynb`.**
  - A referência de 4 circuitos agora é reconstruída em memória, conferida contra
    os valores documentados.
  - Ganhou uma nota de cronologia.
  - A leitura de estabilidade foi corrigida: o p10 de k=5 também é 0,68.
  - Foi reexecutado.
- **`notebooks/season_2026/season_2026_pipeline_coverage.ipynb`:** só o texto da
  conclusão mudou. Não foi reexecutado, porque as saídas não dependem da 7A.

Decisão (k=5) e motivos:
- a distribuição é contínua, então não há grupos naturais;
- k=5 dá quatro categorias com material para o GMM, contra duas em k=3;
- os limites são mais estáveis em km/h;
- k=5 depende menos de um único circuito;
- as cinco categorias refinam as três de k=3.

Custos aceitos: silhouette e ARI mediano menores, 32 registros perto da fronteira
e uma categoria alta praticamente sem intervenção.

Consequências registradas para a 7B: a alta (acima de ~273 km/h) fica fora das
análises principais, e baixa, média-baixa, média e média-alta são usadas. A 7B
acabou implementada sem GMM (seção acima); a alta entra só em freio × alívio.

Limitações:
- a feature é única;
- as categorias são relativas aos 17 circuitos;
- Xangai e Suzuka têm canais congelados;
- o peso de cada circuito vem do número de registros (de 5 a 16);
- não há validação externa;
- a 7A só enxerga rounds com recibo da Etapa 6, então um round nunca processado
  não é detectado (comportamento anterior, mantido).

Pendências (não são ordens):
- Etapa 7B: concluída, sem GMM (seção acima);
- Xangai como circuito complementar, como Suzuka;
- marcadores para Madri e Kuala Lumpur, que exigiriam outra fonte de geometria e
  estão fora do escopo.

README atualizado (seções da 7A e da temporada). Versionado no commit
`7A v2: all eligible 2026 circuits with k=5`.

## Temporada 2026 completa — coleta, cobertura e teste do K-Means (2026-11-13)

Pedido do usuário: baixar todos os circuitos de 2026 já disputados, processá-los
com o pipeline existente (que descarta voltas, trechos e segmentos inválidos) e
testar o K-Means de novo. Pelo calendário do FastF1, a classificação dos rounds 1
a 20 já aconteceu. Nenhum código, parâmetro ou limiar foi alterado.

Persistido no projeto (dados ignorados pelo Git):
- **Coleta dos 15 rounds novos** (2, 4–12, 14–17, 19): `collect_data` (Q) →
  `process_qualifying` → `collect_push_telemetry` → complemento do circuito
  (`collect_circuit` com a sessão em cache + `collect_event`). Todos têm push
  laps (71 a 121); a autenticação F1 TV funcionou.
- **Etapas 4.1 → 6 com `--all`:** os rounds 1, 3, 13, 18 e 20 fizeram skip. 17
  circuitos chegam à Etapa 6 em `success`, com 1.567 push laps, 17.054 passagens
  e 189 registros.
- **Fora:**
  - Madri (14) e Kuala Lumpur (16), sem marcadores de curva na fonte do FastF1
    ("Failed to load circuit info", `circuit_unavailable`): 5.1 inexistente e
    5.3A, 5.3B e 6 `partial`, vazias;
  - São Paulo (20), molhado e sem push laps.
- **Observações por circuito:**
  - o recibo da 4.1 fica `partial` em todos os rounds com push laps, como antes;
  - Xangai tem a 5.3A `partial`, com as etapas seguintes em `success`;
  - México tem só 5 registros (sequências T1–T3, T4–T6, T7–T11 e T12–T16, mais
    a T17);
  - Monza já não tinha `Distance` no circuito bruto, sem bloquear a 5.1.
- **Qualidade:** Xangai concentra canais congelados (191 trechos em 72 voltas,
  32% das passagens `insufficient_data`), como Suzuka (27%). Nos outros
  circuitos, as passagens insuficientes ficam entre 4% e 9%.
- **Comparabilidade:** os pares prioritários são comparáveis em quase todos os
  registros. Exceções: RUS–ANT em Baku (0 de 15, ANT tem só 1 push lap) e em
  Xangai (7 de 11).
- **Modelo da 7A:** nesta etapa, o persistido (`corner_categories`) não foi
  alterado e continuou o de 4 circuitos. Depois, ele foi substituído pela versão
  2 (seção acima).

Somente nos notebooks `notebooks/season_2026/season_2026_pipeline_coverage.ipynb`
(8 células de código, 1 figura) e
`notebooks/season_2026/season_2026_step_7a_kmeans_all_circuits.ipynb` (9
células, 4 figuras). Ambos rodaram sem erros e preservaram raw/processed. O
segundo recalcula a 7A em memória com as funções do pacote (`_load_round`,
`record_rows`, `evaluate`, `classify`):
- **Dataset:** 188 registros elegíveis. Mônaco T5–T8 fica `insufficient_data`,
  com 4 pilotos. Os 43 registros originais têm a mesma velocidade.
- **Distribuição:** contínua; o vazio de 127–150 km/h sumiu.
- **Silhouette e ARI mediano** (bootstrap de 300 reamostragens):

  | k | Silhouette | ARI mediano | Mudam ao tirar um circuito (máx.) |
  | --- | ---: | ---: | ---: |
  | 2 | 0,674 | 0,98 | 1 |
  | 3 | 0,609 | 0,96 | 17 (Silverstone) |
  | 4 | 0,563 | 0,73 | 46 |
  | 5 | 0,565 | 0,88 | 11 (Miami) |

- **Limites:** k=3 em 156 e 240 km/h; k=5 em 109, 160, 219 e 273 km/h.
- **Utilidade para a 7B:**
  - com k=5, quatro categorias têm intervenção suficiente (921 a 3.263
    passagens); a categoria mais rápida tem 63 passagens com intervenção, em 4
    registros;
  - com k=3, a alta tem 337 passagens com intervenção.
- **Relatividade:** com os limites de 17 circuitos, 7 dos 43 registros originais
  descem uma categoria.

Conferência não persistida: o mesmo teste rodou antes numa cópia no scratchpad,
com o pipeline da 7A, e deu números idênticos.

O alerta de não rodar `train_corner_categories` antes de decidir os rounds sem
marcadores ficou resolvido na versão 2 da 7A (seção acima). Lá também estão as
decisões sobre o tratamento desses rounds e sobre k=5. Continua pendente tratar
Xangai como complementar, como Suzuka.

Notebooks e documentação versionados no commit
`Season 2026: pipeline coverage and all-circuits K-Means test`.

## Etapa 7A versão 1 — 4 circuitos e k=3 (2026-11-13, substituída)

Esta seção registra a primeira versão. O produto persistido hoje é o da versão 2,
com 17 circuitos e k=5 (seção no topo). Os números abaixo valem para a v1, que o
notebook oficial reconstrói em memória para comparação.


Implementada a partir do prompt do GPT, com os 7 ajustes da revisão e k=5
acrescentado à avaliação a pedido do usuário.

- **Código:** `src/f1_analysis/ml/corner_categories/` (parameters, schema,
  dataset, model, pipeline, cli) e `scripts/train_corner_categories.py`. É o
  primeiro pacote `ml/`.
- **Versões:** algoritmo e schema na versão 1.
- **Dependência nova:** extra `ml = ["scikit-learn>=1.5,<2"]` no `pyproject.toml`.
  Foi instalado no `.venv` o scikit-learn 1.9.1, que traz o joblib 1.6.0; numpy,
  pandas e pyarrow não mudaram, e a Etapa 6 continuou com skip.

Decisões:
- **Unidade:** um registro estrutural da 5.3A por circuito (43 observações), não
  as passagens.
- **Feature única:** mediana das medianas por piloto de `AnchorSpeedKmh` (cada
  piloto com pelo menos 2 passagens); a dispersão é o IQR das medianas. O
  mínimo associado entra só como descrição.
- **Cobertura:** 10 passagens e 5 pilotos. Hoje não exclui nenhum registro; o
  pior tem 14 pilotos e 47 passagens.
- **Modelo:** K-Means 1D em km/h, **sem scaler** (ajuste 1), com
  `random_state = 42` e `n_init = 20`. Avalia k = 2, 3, 4 e 5. Os nomes saem da
  ordem dos centroides (`low`/`medium`/`high`; `medium_low`/`medium_high` para
  k = 4 ou 5), e `ClusterId` guarda o rótulo original.
- **Limites aprendidos registrados** (ajuste 2): ~141 e ~220 km/h, relativos a
  estes quatro circuitos.
- **`NearBoundary`** (ajuste 3): marca quando a distância ao limite não supera o
  IQR entre pilotos.
- **Cruzamento categoria × `RowType`** (ajuste 4): fica no recibo e no notebook.
- **Modelo persistido em joblib, com hash conferido antes de carregar** (ajuste
  5).
- **Fingerprint global** (ajuste 6): todos os `driving_features` da temporada,
  parâmetros e versões das bibliotecas.
- **Nomes para k ≠ 3** (ajuste 7): previstos.
- **Fontes indisponíveis ou desatualizadas:** status `partial`, sem treino nem
  modelo.

Persistido em `data/processed/corner_categories/season=2026/Q/`
(`corner_categories.parquet`, `kmeans_model.joblib`, `processing.json`):

| k | Silhouette | Inércia | Tamanhos | Centroides (km/h) |
| --- | ---: | ---: | --- | --- |
| 2 | 0,652 | 44.448 | 18/25 | 115/238 |
| 3 (escolhido) | 0,635 | 17.016 | 13/13/17 | 98/184/257 |
| 4 | 0,598 | 9.425 | 13/9/10/11 | 98/172/224/269 |
| 5 | 0,594 | 6.136 | 12/6/8/11/6 | 96/154/199/242/283 |

Por que k=3:
- **k=2** separa só lento e rápido, juntando Monza T1/T2 (71 km/h) com Suzuka
  T13/T14 (168 km/h).
- **k=3** tem silhouette próximo do máximo, grupos equilibrados e o limite
  inferior no maior vazio da distribuição (127–150 km/h).
- **k=4 e k=5** cortam faixas contínuas; o k=5 cria uma classe de 6 registros,
  todos passagens.

Resultado:
- **Categorias:** baixa com 13 registros (71–127 km/h), média com 13 (150–217) e
  alta com 17 (225–298).
- **Por circuito** (baixa/média/alta): Austin 6/2/8, Austrália 3/3/4, Monza
  2/4/2, Suzuka 2/4/3. Interlagos não tem registros.
- **Passagens:** as 14 do tipo `passage` estão todas na alta. A alta tem só 3
  complexos com intervenção recorrente: Austrália T9/T10, Austin T5/T6 e Austin
  T17.
- **Perto da fronteira:** Austrália T12 (217 km/h), Suzuka T18 (225) e Austin
  T5/T6 (230).

Conferências não persistidas (scripts e cópia temporários):
- **Recontagem independente fora do pacote:** sem `f1_analysis` nem o
  scikit-learn, com o ótimo exato do K-Means 1D por busca exaustiva. Inércia,
  silhouette, tamanhos, centroides, cobertura, velocidades e categorias de k = 2
  a 5 bateram, sem divergência. O scikit-learn achou o ótimo global.
- **Cópia:**
  - a primeira execução reproduziu Parquet e modelo byte a byte;
  - sem mudança, fez skip, e `--force` gerou os mesmos arquivos;
  - modelo corrompido ou Parquet apagado foram regenerados idênticos;
  - k=5 regenerou, e k=3 restaurou o original;
  - uma saída da Etapa 6 alterada gerou `partial` sem modelo (27 registros
    `not_trained`), e a restauração voltou ao idêntico.
- **Dados reais:** rodar de novo fez skip. Fora de `corner_categories`, nenhum
  arquivo de `data/` mudou.
- **Ruff:** aprovado.

Somente no notebook `notebooks/step_7a_kmeans_corner_categories.ipynb` (12
células de código, 3 figuras inspecionadas, sem erros):
- **Diagnóstico de agregação:** com a mediana de todas as passagens no lugar da
  mediana das medianas, a velocidade muda no máximo 2,5 km/h e nenhuma categoria
  muda.
- **Preparação para a 7B:** baixa e média têm ~1.060–1.090 passagens com features
  de intervenção cada. A alta tem 226, das quais 191 vêm de Austrália T9/T10,
  Austin T5/T6 e Austin T17.

Limitações:
- a velocidade no anchor não é velocidade de apex e, em complexos, é o menor
  valor entre os marcadores;
- as categorias são relativas aos quatro circuitos; um circuito novo pode mudar
  centroides e limites;
- a categoria alta é quase toda de passagens sem intervenção;
- três registros ficam perto da fronteira;
- não há validação contra uma classificação oficial de curvas.

Pendências (não são ordens): a Etapa 7B (GMM), com a categoria de velocidade
como contexto, ligada pela chave `Season`/`Round`/`Session`/`ComplexId`, e
cautela com a categoria alta. README atualizado. Versionado no commit
`7A: K-Means corner speed categories`.

## Etapa 6 — features de pilotagem por passagem, concluída (2026-11-12)

Implementada a partir do prompt do GPT, com os 8 ajustes da revisão e dois
refinamentos encontrados na validação. Os produtos das etapas 4.x e 5.x são apenas
lidos.

- **Código:** `processing/driving_features/` (parameters, schema, extraction,
  pipeline, cli) e `scripts/process_driving_features.py`.
- **Versões e parâmetro:** algoritmo e schema na versão 1. O único parâmetro é
  `max_anchor_speed_delta_seconds` (0,25 s).
- **Reutilização:**
  - da 5.3B: `_read`, `_sha`, `_raw_hashes`, `ANCHOR_COLUMNS` e `windows._anchor`
    (critério de uso do anchor);
  - da 5.3A: `prepare_car` (máscara de validade);
  - da 5.4: `_implementation_current`.

Decisões:
- **Unidade e saída:** uma linha por passagem da 5.3B, com as oito features do
  prompt, `<Feature>Status` de vocabulário fixo e `Min`/`Max` nas temporais
  (centro = ponto médio). Também vêm `Team`, os IDs de origem e
  `FeatureLimitations`. Não há normalização nem preenchimento.
- **Reaproveitamentos (ajustes 1–3):**
  - o início vem da janela operacional da 5.3B, sem recalcular a partir dos
    eventos;
  - a recuperação final é a que coincide com o `FullThrottleReturn` da 5.3B;
  - o alívio usa o `ThrottleMinPercent` da 4.2;
  - a duração da frenagem usa o `BrakeDurationMin/MaxSeconds` da 4.1.
- **Austin (ajuste 5):** episódio não resolvido (`shared_episode_unresolved` da
  5.3B) leva a `ambiguous_assignment`. Episódio cedido por passagem é calculado,
  com `includes_ceded_episode`.
- **`BrakeObserved`:** True/False/null com motivo, regras do prompt. Os freios
  `braking_only_at_full_throttle` ficam fora das métricas, em
  `SuspectBrakingEventIds`.
- **Busca de frenagem com lado ausente (refinamento 1):** sem um lado da janela de
  referência (anchor vizinho bloqueado), a busca por frenagem não atribuída usa,
  nesse lado, o limite da janela local, e a passagem recebe
  `brake_search_local_window_side`. Sem isso, 14 passagens sem intervenção de
  Monza (T3/T10 nas voltas congeladas) viravam Unknown.
- **Velocidade no anchor (refinamento 2):** exige amostra válida em todos os
  anchors do registro (`partial_anchor_coverage`) e passagem fora de
  `insufficient_data`. As pontas dos saltos implausíveis de Speed do recibo 4.1
  também ficam fora.
  - **Motivo:** na Roggia congelada de Monza, a amostra válida mais próxima do
    anchor dava 131–183 km/h, contra 104–124 km/h nas voltas normais. Quando
    faltava um anchor, o menor valor vinha só da saída da chicane.
  - **Custo:** a cobertura caiu de 757/990/1.316/887 para 715/930/1.283/661. As
    passagens sem intervenção mantiveram o valor.

Persistido em `data/processed/driving_features/season=2026/round=R/Q/`
(`driving_features.parquet` e `processing.json`):

| | Monza | Austrália | Austin | Suzuka |
| --- | ---: | ---: | ---: | ---: |
| Passagens (push laps) | 768 (96) | 1.010 (101) | 1.344 (84) | 963 (107) |
| AssociatedMin / AnchorSpeed | 557 / 715 | 688 / 930 | 808 / 1.283 | 508 / 661 |
| BrakeObserved True/False/Unknown | 538/178/52 | 588/347/75 | 681/553/110 | 483/193/287 |
| BrakeDuration / LiftMin | 536 / 3 | 583 / 103 | 676 / 64 | 444 / 15 |
| Início / Recuperação / Duração operacional | 539/535/532 | 683/678/665 | 743/739/736 | 469/486/449 |
| Anchors aceitos / rejeitados | 1.021/10 | 1.364/27 | 1.642/5 | 1.710/169 |

Interlagos: produto vazio tipado, `success`.

Conferências do prompt:
- **Monza:**
  - LEC17 T1/T2 tem AssociatedMin 74 (mínimos 4 e 5), frenagem de 3,62 s
    [3,04–4,20], início −2,06 s e recuperação de 2,50 s.
  - HAM e LEC são praticamente iguais na T1/T2.
  - T3 e T10 têm velocidade no anchor em 92 e 93 das 96 voltas.
  - A Roggia congelada não recebe métricas.
- **Austrália:** na T9/T10, PIA freia nas 7 voltas; NOR só na volta 2, e nas outras
  alivia até 0%. Na T12, 31 passagens com freio e 61 só de alívio.
- **Austin:** as 18 passagens com episódio não resolvido não recebem métricas de
  intervenção; a velocidade no anchor fica em 17.
- **Suzuka:** regiões congeladas sem métricas, ao lado de regiões utilizáveis da
  mesma volta (RUS5).

Conferências não persistidas (scripts e cópia temporários):
- **Recontagem independente fora do pacote:** sem importar `f1_analysis` e
  recalculando a validade a partir do raw. Cobriu as 4.085 passagens, com as oito
  features, os status, os IDs e os brackets, sem divergência.
- **Cópia de Monza com o código final:**
  - a primeira execução gerou Parquet idêntico ao real;
  - skip;
  - `--force` idêntico;
  - saída corrompida ou apagada regenerada idêntica;
  - a mudança de tolerância invalidou, e o padrão restaurou o original;
  - 5.4, 4.2 ou 5.1 alteradas geraram `partial` vazio, e a restauração voltou ao
    idêntico.
- **Dados reais:** `--all` fez skip nos cinco rounds. Fora de `driving_features`,
  nada mudou em `data/` (snapshot antes e depois).
- **Ruff:** aprovado em `src`, `scripts` e `notebooks`.

Somente no notebook `notebooks/step_6_driving_features.ipynb` (13 células de
código, 6 figuras inspecionadas, sem erros; o snapshot preservou 539 arquivos):
- **Agregados por piloto e registro:** N, mediana, mín./máx., IQR e taxa de
  frenagem.
- **Pares nos três circuitos principais:** as diferenças entre medianas foram de
  0,03–0,22 s na frenagem, 0,13–0,44 s na recuperação e 1,25–3,0 km/h no anchor,
  em geral menores que o IQR entre voltas. Exceções:
  - na frenagem, só RUS–ANT em Monza;
  - na recuperação, 4 de 9 combinações de par e circuito.

  O contraste mais nítido entre companheiros é frear × aliviar.
- **Prontidão para os modelos:**
  - os 43 registros têm velocidade no anchor agregável (≥10 passagens de ≥5
    pilotos);
  - 2.375 passagens têm frenagem conhecida, início e recuperação.

Limitações:
- a resolução temporal (brackets de 0,28–0,60 s) é da ordem das diferenças entre
  companheiros;
- o início relativo é deslocamento temporal, não ponto de frenagem no espaço;
- a velocidade no anchor não é velocidade de apex;
- o freio binário só dá duração, não intensidade;
- Austin T5–T9 fica sem features de intervenção nas 9 voltas disputadas;
- Suzuka segue complementar.

Pendências (não são ordens): a Etapa 7 deve definir a escala do K-Means entre
registros, a normalização do GMM (por região ou relativa ao companheiro), o
tratamento das features condicionais sem preenchimento com zero e o uso de
`OperationalDurationSeconds` só como contexto. README atualizado. Versionado no
commit `6: driving features per passage`.

## Etapa 5.4 — associação de eventos e mínimos às passagens, concluída (2026-11-12)

Implementada a partir do prompt do GPT, com os ajustes A–G da revisão e dois
refinamentos encontrados na validação. Os produtos de 4.x, 5.2, 5.3A e 5.3B são
apenas lidos.

- **Código:** `processing/complex_associations/` (parameters, schema, matching,
  pipeline, cli) e `scripts/process_complex_associations.py`.
- **Versões e parâmetros:** algoritmo e schema na versão 1, sem parâmetros
  próprios; os limiares de pleno vêm do recibo da 5.3B, herdados da 5.3A.
- **Reutilização:** da 5.3B, `_load_dependency`, `_raw_hashes`, `_read`, `_sha` e
  `_source_root`; da 5.3A, `prepare_car`, `interval_quality` e
  `sustained_full_throttle_duration`.

Decisões:
- **Junção como base.** Evento → episódio da 5.3A (`EventIds` e
  `episode_audit.event_records` do recibo) → passagem da 5.3B
  (`OperationalEpisodeIds`). A identidade é `<EventType>:<EventNumber>`.
- **Qualidade antes da associação.** Tokens de exclusão da 4.x levam a
  `excluded_event`; episódio censurado, a `ineligible_episode`. Ambos ficam
  `unassigned`.
- **Candidatos elegíveis:** entram pela contiguidade com a janela operacional mais
  próxima, sem pleno sustentado entre eles (limiares da 5.3A) e com o trecho
  coberto. Se forem contíguos a duas passagens, ficam `ambiguous`.
- **Disputas de Austin:** ficam `ambiguous`, sem desempate; a 5.3A e a 5.3B não
  dão evidência adicional.
- **Fora de episódios:** só é atribuído o evento contido em uma única janela
  operacional. O overlap segue a frenagem relacionada quando ela tem passagem
  única.
- **Freio só a pleno (refinamento):** os `full_throttle_braking_events` da 5.3A
  recebem `braking_only_at_full_throttle`, e a passagem,
  `braking_only_at_full_throttle_present`. Status e elegibilidade não mudam. São
  72 eventos; só 2 foram atribuídos (Suzuka, ANT8 e BOT8), dentro de episódios
  com outra frenagem.
- **Mínimos (refinamento):** janela operacional única leva a `assigned`; duas, a
  `ambiguous`. Sem janela operacional, a janela local só vale em passagens
  `not_detected`/`shared_with_neighbor`. Em `insufficient_data`, o mínimo fica
  `unassigned/intervention_undetermined_passage`, com a passagem candidata e
  `minima_in_undetermined_local_window` na passagem.
  - **Motivo:** a versão anterior aceitava a janela local de qualquer passagem sem
    janela operacional. Assim atribuía mínimos de trechos congelados, como GAS2 M4
    (145 km/h) na Roggia. O prompt pede evitar atribuições ancoradas em anchors
    comprometidos e reserva a janela local às passagens sem intervenção.
  - **Impacto:** 27/66/17/202 mínimos deixaram de ser atribuídos, dos quais
    11/13/9/94 `complete`.
  - **Descartado antes:** um filtro por `LocalCoverageStatus`, que misturava
    cobertura com associação.
- **Elegibilidade separada:** `EventEligible` exige evento não excluído e
  `complete`; `MinimumEligible`, mínimo `complete`.
- **Fontes:** só roda com a 5.3B atual (seleção, telemetrias, saída, implementação
  e schema) e com o recibo da 5.3A referido por ela. Eventos 4.x e mínimos 5.2
  precisam ter os hashes consumidos pelas etapas anteriores. Fonte desatualizada
  gera produtos vazios tipados e `partial`; sem push laps, o resultado é vazio e
  `success`.

Persistido em `data/processed/complex_associations/season=2026/round=R/Q/`
(`event_assignments`, `minimum_assignments`, `passage_associations` e
`processing.json`):

| | Monza | Austrália | Austin | Suzuka |
| --- | ---: | ---: | ---: | ---: |
| Eventos assigned/ambiguous/unassigned | 2.833/0/198 | 3.592/6/254 | 3.903/128/212 | 3.690/0/1.184 |
| Via episódio / contiguidade / janela | 2.829/4/0 | 3.542/50/0 | 3.903/0/0 | 3.679/6/5 |
| Excluídos / censurados / fora / separados | 34/124/32/8 | 6/152/66/30 | 8/130/42/32 | 436/583/147/18 |
| Mínimos assigned/ambiguous/unassigned | 651/0/628 | 978/0/481 | 1.042/47/308 | 931/0/634 |
| Mínimos por janela operacional / local | 632/19 | 954/24 | 947/95 | 917/14 |
| Mínimos em janela local de `insufficient_data` | 27 | 66 | 17 | 202 |
| Freios só a pleno (atribuídos) | 6 (0) | 16 (0) | 10 (0) | 40 (2) |

Interlagos: três produtos vazios tipados, `success`.

Conferências do prompt:
- **Monza:**
  - LEC17 T1/T2 tem `braking:1`/`braking:2`, reduções 1/4, recuperações 3/5,
    overlap 2 e os mínimos M4 (83 km/h, `weak`) e M5 (74 km/h, `prominent`); HAM5
    segue o mesmo padrão.
  - Os 32 eventos congelados ficam excluídos, com tokens preservados. A T4/T5 dessas
    voltas fica `insufficient_data` em 15 passagens, sem atribuições.
  - T3/T10 aparecem nas 96 voltas.
- **Austrália:**
  - NOR e PIA têm o mesmo `ComplexId`. Na T9/T10, PIA freia nas 7 voltas, e NOR só
    na volta 2.
  - As 19 passagens observadas sem frenagem têm redução atribuída.
  - Na T12, 10 de 11 mínimos são `weak`. As 35 passagens com mínimos quase
    empatados preservam os dois.
- **Austin:** nenhuma das 9 disputas teve atribuição exclusiva. Os 128 eventos e os
  47 mínimos ficam ambíguos, sem dupla contagem.
- **Suzuka:**
  - Nas 243 passagens com candidatos, 885 eventos vêm de trechos comprometidos (532
    censurados e 353 excluídos), 6 entram por contiguidade, incluindo a Dunlop de
    ANT2, e 4 ficam separados.
  - Em RUS5, T1/T2, T3–T7 e T16/T17 seguem utilizáveis.
  - A T15 não tem eventos atribuídos.

Conferências não persistidas (scripts e cópia temporários):
- **Recontagem independente fora do pacote:** sem importar `f1_analysis` e com a
  contiguidade recalculada no raw. Cobriu 16.000 eventos, 5.700 mínimos e 4.085
  passagens, inclusive listas, contagens, limitações e elegibilidade, sem
  divergência.
- **Cópia de Monza com o código final:**
  - a primeira execução gerou Parquets idênticos byte a byte aos reais;
  - sem mudança, fez skip;
  - `--force` gerou os mesmos arquivos;
  - saída corrompida ou apagada foi regenerada idêntica;
  - 5.3B ou 4.2 alteradas geraram `partial` vazio, com o motivo no recibo, e a
    restauração voltou ao idêntico.
- **Diff das saídas reais antes e depois dos refinamentos:** só mudaram as
  limitações dos 72 freios a pleno e as decisões dos mínimos em passagens
  `insufficient_data`.
- **Dados reais:** `--all` fez skip nos cinco rounds. Fora de
  `complex_associations`, nenhum arquivo de `data/` mudou.
- **Ruff:** check e format aprovados em `src`, `scripts` e `notebooks`. O
  `format --check .` acusa um bloco de código antigo do README (Monza 2024),
  anterior a esta etapa.

Somente no notebook `notebooks/step_5_4_complex_associations.ipynb` (13 células de
código, 9 figuras inspecionadas, sem erros; o snapshot preservou 529 arquivos):
- as dez regras de integridade, conferidas contra os produtos de origem;
- gráficos de episódios × eventos × mínimos: LEC17/HAM5, NOR14/PIA16, NOR5/PIA16
  (Austin) e ANT2/RUS5;
- cobertura dos pares prioritários: nos complexos, menos de 2 passagens
  utilizáveis só em Austin (NOR nas T5/T6 e T7–T9, pelas disputas; T17 para todos,
  exceto NOR);
- prontidão por feature da etapa 6, só com contagens, sem calcular features.

Limitações:
- a contiguidade é uma regra temporal, não prova de pertencimento físico;
- a janela local é aproximada;
- mínimos em passagens `insufficient_data` não são atribuídos (94 `complete` em
  Suzuka);
- `braking_only_at_full_throttle` só marca o evento;
- Austin T5–T9 depende da fronteira ambígua da 5.3A;
- Suzuka segue complementar.

Pendências (não são ordens): a etapa 6 (features), que deve decidir o uso dos
ambíguos e das limitações e aplicar a regra de comparabilidade. As pendências
anteriores continuam. README atualizado. Versionado no commit
`5.4: event and minimum associations per passage`.

## Etapa 5.3B — passagens por volta, concluída (2026-11-12)

Implementada a partir do prompt do GPT, com os ajustes A–G da revisão (o Codex
ficou sem tokens antes de implementar). Os produtos de 4.x, 5.1, 5.2 e 5.3A são
apenas lidos. Código em `processing/complex_regions/` (parameters, schema, windows,
pipeline, cli) e `scripts/process_complex_regions.py`. Algoritmo e schema na versão 1.
Reutiliza da 5.3A `prepare_car`, `interval_quality`, `_runs` e
`sustained_full_throttle_duration`, além da leitura de seleção e telemetria.

Decisões:
- **Unidade:** uma linha por push lap × registro estrutural da 5.3A, incluindo
  passagens e provisórios.
- **Referência:** pontos médios temporais entre os anchors externos de registros
  vizinhos, em intervalo semiaberto que particiona a volta. Os extremos são
  limitados pela própria volta, sem fechamento. Um anchor com alerta bloqueante
  (mesmo critério da 5.3A) deixa o lado ausente, registrado.
- **Local:** primeiro e último anchor ± 1 s, dentro da referência, para todos os
  registros.
- **Operacional:** união dos episódios 5.3A associados aos marcadores (do recibo
  da 5.3A, `audit.laps`), sem reassociar eventos.
  - Início na primeira amostra de intervenção; fim no primeiro retorno ≥95%.
  - Confirmação do pleno (limiares herdados) separada, até o próximo episódio ou o
    fim da volta.
  - Brackets `Earliest/Latest` registram a incerteza de amostragem.
  - Censura quando há marcador insuficiente nas pontas ou quando a amostra anterior
    ao início é inválida ou separada por gap.
- **Intervenção é observação por volta.** Passagens cedem episódios
  compartilhados a grupos; disputas entre grupos ficam marcadas
  `shared_episode_unresolved` para a 5.4.
- **Qualidade:** `insufficient_data` só quando a intervenção é indeterminada ou,
  sem janela operacional própria, quando o anchor ou a janela local estão
  comprometidos. Com intervenção observada, defeitos fora da janela operacional
  tornam a passagem `partial`. A primeira versão marcava como insuficientes
  passagens de complexos longos com janela operacional íntegra (T3–T7 de Suzuka,
  janela local de ~12 s) e foi corrigida.
- **Fontes:** a 5.3A, os anchors, os mínimos e o recibo 4.1 precisam ser
  idênticos aos que a 5.3A consumiu; se não forem, o produto fica vazio, tipado e
  `partial`. Sem push laps, o produto vazio é `success`, como na 5.3A.
- **Parâmetros:** o único parâmetro próprio é `anchor_context_seconds` (1,0).

Persistido em `data/processed/complex_regions/season=2026/round=R/Q/`
(`complex_passages.parquet` e `processing.json`):

| | Monza | Austrália | Austin | Suzuka |
| --- | ---: | ---: | ---: | ---: |
| Passagens (complete/partial/insufficient) | 768 (643/81/44) | 1.010 (843/113/54) | 1.344 (1.216/75/53) | 963 (539/166/258) |
| Janelas operacionais (2+ episódios) | 542 (28) | 700 (47) | 764 (85) | 509 (99) |
| Sem intervenção / episódio cedido | 181/1 | 251/5 | 494/33 | 193/3 |
| Episódios compartilhados (disputas) | 1 (0) | 5 (0) | 38 (9) | 3 (0) |
| Pleno confirmado | 537 | 674 | 698 | 497 |
| Censura esquerda/direita | 3/7 | 13/22 | 3/8 | 40/23 |
| Ultrapassagens da referência (início/fim) | 0/6 | 2/35 | 133/188 | 1/70 |

Interlagos: produto vazio tipado, `success`.

Todas as conferências do prompt foram atendidas:
- **Monza:** T1/T2 é uma única passagem (dois mínimos na mesma janela em 7 de 9 de
  LEC/HAM). Roggia congelada não fica `complete`. T3/T10 continuam passagens; T6 e
  T7 continuam separados.
- **Austrália:** T9/T10 e T13/T14 permanecem agrupados. Na T12, 77 de 93 janelas
  começam sem freio; NOR e PIA têm a mesma região.
- **Austin:** T5/T6 e T7/T8/T9 continuam provisórios e separados. A T4 cede o
  episódio em 24 voltas, e há 9 disputas.
- **Suzuka:** T3–T7 é uma unidade com marcadores e anchors acessíveis. Os
  congelamentos são identificados por passagem, e 86 de 107 voltas têm regiões
  completas ao lado das comprometidas.

Conferências não persistidas (scripts e cópia temporários):
- **Recontagem independente fora do pacote:** 4.085 linhas, 21 campos, sem
  divergência.
- **Cópia de Monza:**
  - sem mudança, fez skip;
  - `--force` gerou Parquet idêntico byte a byte;
  - mudança de parâmetro invalidou;
  - saída corrompida ou apagada foi regenerada;
  - 5.3A ou recibo 4.1 alterados geraram `partial` com fonte desatualizada;
  - a restauração reproduziu o arquivo idêntico.
- **Dados reais:** `--all` fez skip nos cinco rounds. Os 499 arquivos anteriores
  ficaram intactos (hash e mtime); surgiram 10 arquivos novos, só em
  `complex_regions`.

Somente no notebook `notebooks/step_5_3b_complex_regions.ipynb` (11 células de
código, 11 figuras inspecionadas, sem erros; o snapshot preservou 509 arquivos):
- cobertura por piloto × registro;
- gráficos com as três janelas;
- prontidão para a 5.4:
  - episódios candidatos em 33/61/29/243 passagens;
  - retorno não sustentado seguido de candidato em 2/19/4/10 passagens;
  - mínimos candidatos em 663/748/860/678 passagens.

Limitações:
- a referência é computacional, e ultrapassagens são esperadas onde os
  marcadores são próximos;
- a janela local é aproximada;
- a associação é a da 5.3A, com margem de 0,5 s; por exemplo, o alívio antes da
  Dunlop em ANT2 fica como candidato;
- os mínimos candidatos incluem `weak` e sem classe;
- `NoDetectedIntervention` não prova ausência de freio.

### Decisão para a etapa 6: comparabilidade entre companheiros (2026-11-12)

Acordado com o usuário depois da análise da qualidade de Suzuka:
- As comparações entre companheiros usam somente regiões (registros da 5.3A) em
  que os dois pilotos têm pelo menos 2 passagens utilizáveis (`complete` ou
  `partial`) na 5.3B.
- Suzuka entra como circuito complementar, com ressalva explícita. As conclusões
  principais se apoiam em Monza, Austrália e Austin. Em Suzuka, Cadillac (3 de 9
  regiões comparáveis) e Haas (4 de 9) quase não permitem comparação.
- O tratamento conservador continua: exclusão por passagem, sem interpolar,
  reconstruir ou coletar de novo para recuperar trechos congelados, já que a fonte
  da F1 é a mesma.

Base da decisão (contagem em memória sobre os Parquets da 5.3B, não persistida):

| | Monza | Austrália | Austin | Suzuka |
| --- | ---: | ---: | ---: | ---: |
| Pares equipe×região com os dois pilotos com ≥2 passagens utilizáveis | 77/88 (88%) | 79/80 (99%) | 174/176 (99%) | 81/99 (82%) |

Em Suzuka, a fração utilizável cai ao longo da volta:

| Região | T3–T7 | T8/T9 | T1/T2 | T10/T11 | T16/T17 | T12 | T13/T14 | T18 | T15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Utilizável | 88% | 85% | 83% | 79% | 76% | 74% | 64% | 59% | 50% |

Ficaram sem nenhuma passagem utilizável ALB na T1/T2, OCO na T15 e ALO na T18. A
causa são os canais do carro congelados: 198 trechos em 68 de 107 voltas, de 21 dos
22 pilotos, cerca de 830 s (perto de 9% do tempo de telemetria car). Nesses trechos
a posição segue normal, o que indica falha do canal de telemetria do carro; a causa
exata não é conhecida.

Pendências (não são ordens): a 5.4, com associação definitiva das disputas e dos
candidatos; as pendências anteriores continuam. README atualizado. Versionado no
commit `5.3B: complex regions per lap`.

## Generalização da 5.3A — Suzuka e Austin (2026-11-12)

Pedido: executar o pipeline atual em Austin e Suzuka **sem alterar thresholds**,
avaliar plausibilidade dos complexos, fronteiras ambíguas e problemas realmente
bloqueantes, sem exigir resultado perfeito, e visualizar no traçado os complexos
e as curvas isoladas. Nenhum código, parâmetro, limiar ou schema do pipeline foi
alterado.

Execução com as CLIs existentes, como na Austrália: collect_data (Q, `--round`) →
process_qualifying → collect_push_telemetry → complemento do circuito
(`collect_circuit(load_session(2026, R, "Q", telemetry=True))` + `collect_event`,
com a sessão em cache) → 4.1 → 4.2 → 5.1 → 5.2 → 5.3A, nos rounds 3 (Suzuka,
Japanese GP, 2026-03-28) e 18 (Austin, United States GP). Calendário FastF1 3.9.2:
Austrália 1, Suzuka 3, Monza 13, Austin 18, São Paulo 20.

A primeira tentativa de coleta foi bloqueada pelo CloudFront do live timing
(`403 Request blocked` antes da autenticação), com a VPN do usuário ligada:
- o token F1 TV estava válido;
- o FastF1 3.9.2 é a versão mais recente;
- o espelho do FastF1 não tem 2026 (o mesmo sintoma aparece na issue #988 do FastF1);
- o FastF1 só registra `Failed to load ...`.

Ficaram quatro tentativas `partial`/`failed` no manifesto, sem arquivos. Com a VPN
desligada, a coleta funcionou.

Persistido em season=2026/round=3 e round=18:
- **Suzuka:**
  - voltas: 324 raw, 126 válidas, 107 push laps de 22 pilotos; segmentos Q1/Q2/Q3
    com 164/101/59 voltas;
  - DRY inferido pelos compostos;
  - 107 telemetrias com car e pos; 18 marcadores com Distance após o complemento;
  - eventos: 1.064 frenagens (998 complete/66 incomplete) e 3.810 de acelerador;
    4.1/4.2 `partial`;
  - anchors: 1.579 mapped/347 ambiguous/0 unmapped; mínimos: 718 prominent/435
    weak/412 sem classe;
  - 5.3A `success`: 928 episódios (678 elegíveis, 258 sem marcador); associações
    1.114 associated/294 sem intervenção/518 insuficientes/0 ambíguas.
- **Austin:**
  - voltas: 280 raw, 94 válidas, 84 push laps de 22 pilotos; DRY;
  - 84 telemetrias; 20 marcadores;
  - eventos: 878 frenagens (865/13) e 3.365 de acelerador;
  - anchors: 1.361/319/0; mínimos: 724/511/162;
  - 5.3A: 884 episódios (849 elegíveis, 43 sem marcador); associações
    1.103/505/71/1.
- **Grupos de Suzuka:** T1/T2\*, T3–T7, T8/T9, T10/T11, T13/T14, T16/T17\*;
  passagens T12, T15, T18.
  - Nenhuma fronteira estrutural ambígua; de 14 a 22 pilotos elegíveis.
  - T3 (14 de 22 pilotos) e T10 (12 de 22) são intermitentes.
- **Grupos de Austin:** T1\*, T5/T6\*, T7/T8/T9\*, T11, T12, T13/T14, T15, T17, T19,
  T20\*; passagens T2, T3, T4, T10, T16, T18.
  - T6→T7 `ambiguous`: 14 join/8 separate, pleno mediano 0,66 s.
  - T17 é intermitente (9 de 22 pilotos) e forma grupo próprio; as pontes T15→T17 e
    T17→T19 têm 12 pilotos elegíveis.
  - (\* = provisório: fechamento da volta não avaliado ou, em T5–T9, a T6→T7.)
- **Qualidade (recibos 4.1):**
  - Suzuka tem 198 trechos car `invalid` em 68 de 107 voltas, de 21 dos 22 pilotos
    (HAM sem nenhum). São 828 s no total, com máximo de 71 s em OCO11
    (Speed 322/RPM 11229/nGear 8 constantes, Throttle 100↔104, freio).
  - Evidências: brake_at_constant_speed 196, throttle_above_100 194.
  - Os outros circuitos têm muito menos: Austin 4 trechos em 2 voltas, Monza 18 em
    17, Austrália 1.
  - Ficam com dado insuficiente 26,9% das associações e 37,2% das decisões por volta
    de Suzuka, contra 4,2% e 7,7% em Austin, 7,0% e 12,2% em Monza e 6,0% e 10,5%
    na Austrália.
  - Dos 258 episódios sem marcador em Suzuka, 250 são inelegíveis, 173 têm
    frozen_car_channels e 119 começam dentro de um trecho invalid.

Conferências desta tarefa, não persistidas em data (scripts e saídas temporários):
- **Recontagem independente fora do pacote:** 1.074 intervalos de pleno, decisões por
  volta, votos, estados e grupos dos dois rounds iguais aos persistidos. Nenhum
  episódio tem pleno interno ≥0,75 s.
  - O teste "pleno ≥0,75 s entre anchors no mesmo episódio" acusou 8 voltas de
    Suzuka T6→T7.
  - A causa é o fallback por mínimo: em 16 voltas, a T7 se associa ao episódio da T6
    pelo mínimo de velocidade, com o anchor 0,5–1,5 s depois do retorno ao pleno.
  - Não há pleno sustentado antes do retorno (BOR16 tem uma amostra isolada de 96%).
  - O join segue a definição do método e não é defeito; a T6→T7 tem 19 de 22 votos join.
- **5.1:** sem confusão no cruzamento de Suzuka (T10 15% e T15 6% de anchors
  ambiguous). Os maiores índices são de curvas lentas: hairpin de Suzuka 50%, T11
  de Austin 44%, T13 da Austrália 38%.
- **Reexecução sem force:** skip em coleta, seleção, telemetria e processadores, sem
  carregar o FastF1; 4.1/4.2 retornam 1 pelo status `partial` persistido.
- **Snapshot:** dos 349 arquivos anteriores (data, src, scripts, notebooks), só
  `data/raw/manifest.json` mudou. Há 227 arquivos novos, todos dos rounds 3/18, mais
  o notebook.

Somente no notebook `notebooks/step_5_3a_generalization_austin_suzuka.ipynb`:
- **Sensibilidade de 0,25 a 1,50 s**, com aggregate_votes e form_complexes do pacote
  sobre as observações persistidas:
  - Suzuka é estável de 0,5 a 1,5 s; em 0,25 s a T4→T5 fica ambiguous.
  - Austin T6→T7: separate em 0,25 s, ambiguous em 0,5/0,75 s e join a partir de
    1,0 s (T5–T9 formam um complexo).
  - Austin T14→T15: join a partir de 1,25 s (T13/T14/T15).
  - Austin T12→T13: ambiguous em 1,5 s.
- **Mapas** de Suzuka, Austin, Monza e Austrália: complexos em azul, curvas isoladas
  em laranja e passagens em losango cinza. As zonas são os episódios de uma volta de
  referência sem conflito com o consenso; o tracejado marca grupo provisório e o
  marcador meio preenchido, intervenção intermitente.
- **Mapa de onde ocorrem os congelamentos em Suzuka.**
- **Execução:** 9 células de código e 6 figuras inspecionadas, sem erros. O notebook
  verifica hashes e schemas, reproduz votos, consenso e grupos dos quatro circuitos e
  preservou os 499 arquivos raw/processed. Ruff check/format aprovados.

Plausibilidade: Suzuka acompanha o traçado (primeira curva dupla, S-curves +
Dunlop, Degner, dobra + hairpin, Spoon, Casio; 200R/130R/última curva como
passagens em Q). Austin também: esses iniciais sem intervenção pela maioria, T5–T9
dividido por fronteira perto do limiar, T13/T14 em complexo, hairpin/T12/T15/T19/T20
isoladas.

Bloqueios reais: nenhum. Limitações:
- congelamento car em Suzuka (fonte);
- T6→T7 de Austin e dependência do limiar;
- associação da T7 de Suzuka pelo fallback;
- extremidades provisórias;
- Distance exige o complemento manual após a coleta sem telemetria;
- DRY inferido.

Pendências (não são ordens): avaliar se a coleta deve completar Distance sem o
passo manual; as pendências de baixa prioridade da 5.3A continuam. README
atualizado. Versionado no commit `5.3A: Suzuka and Austin validation`. A 5.3B foi
implementada depois (seção acima).

## Etapa 5.3A — concluída e revisada (2026-11-12)

Identificação de complexos operacionais por consenso em
`processing/corner_complexes/`, com CLI `scripts/process_corner_complexes.py`.
Implementada pelo Codex e revisada no mesmo dia (subseção abaixo).
Algoritmo/schema versão 1, mantida porque a etapa ainda não foi publicada;
nenhuma regra das etapas anteriores foi alterada. Sem coleta, FastF1, cache,
interpolação, resampling ou Distance.

Método: episódios vêm dos eventos braking/throttle_reduction 4.x; recuperação,
coasting e overlap fornecem contexto. Redução começa na primeira amostra abaixo
do pleno (a 4.2 pode iniciá-la em 99%); frenagem, no primeiro Brake=True.
Fragmentos sem retorno observado ao pleno são encadeados; com invalid/gap, o
grupo permanece censurado e inelegível, sem afirmar continuidade física. Freio
somente a pleno não inicia episódio e não rompe pleno. Eventos com tokens de
exclusão não sustentam decisões.
Associação: anchor dentro → margem 0,5 s → mínimo complete no episódio vizinho
com anchor temporalmente mais próximo ao platô, sem empate. Candidatos plausíveis
só geram conflito quando sustentam associações diferentes. Distância/gap/shared
e candidate_pool_limited impedem suporte; múltiplos candidatos por si só não.
Ausência de episódio vira insufficient_data sem pleno sustentado entre um
episódio censurado e o anchor, ou com anchor entre um trecho car invalid e o
próximo episódio elegível. Deslocamento com sinal anchor→episódio e distâncias
aos episódios vizinhos ficam persistidos.

Pleno: throttle válido ≥95%, ≥3 amostras, duração observada ≥0,75 s e gap ≤1 s.
Quedas rasas rompem a sequência; contrafactual diagnóstico preserva os gaps de
aquisição. Invalid nunca vira pleno. Todas as sequências ficam persistidas.
Evidência assimétrica por volta: pleno sustentado válido basta para separate,
mesmo com defeito em outro trecho; join exige mesmo episódio ou cobertura integral
sem intermediário censurado; senão, abstenção. Voto por piloto usa a mediana das
durações efetivas das voltas decididas; consenso exige ≥3 pilotos, >2/3
separate, <1/3 join, igualdades ambiguous.
Marcadores: maioria estrita das voltas por piloto, depois mesmos limites.
Passagens não são apagadas/fundidas; pontes ligam os participantes dos dois lados.
insufficient_evidence não é pulado; intermitente sem suporte admite ponte provisória.
Fechamento último→primeiro not_evaluated; os grupos das extremidades são provisórios.

Produtos persistidos em `data/processed/corner_complexes/season=2026/round=R/Q/`:
marker_states, boundary_observations, driver_boundary_votes, boundary_consensus,
corner_complexes (Parquet) e processing.json (hashes, parâmetros, episódios,
associações, rejeições, fontes e auditoria). Valores atuais, após a revisão:
- Monza/R13: 96 voltas/22 pilotos; 11 marcadores, 13 fronteiras (2 pontes + wrap),
  1.152 observações e 286 votos de piloto. Grupos T1/T2, T4/T5, T6, T7, T8/T9, T11;
  passagens T3/T10. T1/T2 e T11 provisórios somente pelo fechamento não avaliado.
  Associações: 784 associated, 74 insufficient_data, 197 sem episódio, 1 ambiguous.
  617 episódios (575 elegíveis), 47 sem marcador.
- Austrália/R1: 101 voltas/19 pilotos; 14 marcadores, 16 fronteiras (2 pontes + wrap),
  1.515 observações e 304 votos. Grupos T1/T2, T3/T4, T6, T9/T10, T11, T12, T13/T14;
  passagens T5/T7/T8. Primeiro/último provisórios pelo fechamento.
  Associações: 1.045 associated, 85 insufficient_data, 273 sem episódio, 11 ambiguous.
  817 episódios (777 elegíveis), 70 sem marcador.
- Interlagos/R20: zero push laps; cinco saídas vazias tipadas, success.
Todas as fronteiras estruturais têm decisão no padrão. Adjacências de passagens
são diagnósticas; Monza T10→T11 tem só 2 pilotos (insufficient_support).
Tabelas integrais com todos os votos, taxas e medianas no README e notebook.

Qualidade e divergências verificadas (persistido):
- Nas 15 voltas congeladas de Roggia, T4 e T5 ficam insufficient_data e T4→T5
  se abstém; COL não vota na T5 (suas voltas elegíveis eram todas congeladas).
- COL17/Austrália: pleno T12→T13 de 1,48 s/6 amostras inclui freio observado sem
  interrompê-lo. T12 se mantém unidade própria, mesmo com técnica sem frenagem.
- T2/Austrália: 18/19 pilotos sustentam intervenção; T5: 4/19, portanto passagem.
  Frequência exploratória por volta não equivale a consenso por piloto.
- T9/Monza: fallback não força um mínimo mais próximo de T8. LEC17: mínimo
  57,856 s, T8 57,756, T9 59,136, fim do episódio 58,495; margem de 0,5 s não cobre.
  A divergência exploratória é preservada, sem recalibrar para reproduzir a pista.
- 67 voltas votam separate por pleno sustentado apesar de gap/inválido em outro
  trecho. 20 ausências após censura seguem passagens por terem pleno sustentado
  antes do anchor (T3/T10 Monza; T2/T5/T7/T8 Austrália).

### Revisão independente e correções (2026-11-12)

Revisão da entrega do Codex com recontagem fora do pacote: pleno de todas as
observações no raw, votos, consenso, estados e grupos conferiram, assim como skip
e force determinístico. Três problemas foram corrigidos em `episodes.py`,
`intervention_matching.py`, `full_throttle.py`, `consensus.py`, `analysis.py` e
nos schemas, conforme análise aprovada pelo usuário (com parecer do GPT):
1. Episódio iniciado ainda a pleno: a redução 4.2 começa logo após o máximo; com
   throttle 99% na reta, o episódio da Parabolica do HAM11 engolia 10,7 s de
   pleno, associava T10 à Parabolica e criava join falso em T10→T11 (que deixava
   essa adjacência ambiguous). Agora a redução começa na primeira amostra <95% e
   a frenagem no primeiro Brake=True. Em 1.329 frenagens reais, 140 começam com uma
   amostra de transição a pleno (já contada no pleno medido) e só 5 com 2–3.
2. Ausência após dado censurado contava como passagem: T5 de Roggia em
   COL2/5/8/14 e GAS2 (posições congelam e depois se atrasam; salto de ~62 m em
   0,22 s em COL2) e BOR2 T11 (gap corta a recuperação; anchor a 87%). Agora:
   censored_episode_without_sustained_return e anchor_after_invalid_car_data.
3. Qualquer gap/inválido no intervalo descartava a volta, mesmo com pleno válido
   (67 de 68 casos). Agora a evidência é assimétrica (Método acima).
Também passaram a ser persistidos EpisodeOffsetSeconds e vizinhos,
IneligibleIntermediateEpisodeIds e o pleno inicial aparado dos episódios.

Antes/depois (versão anterior copiada fora de data, temporária): grupos e
passagens idênticos; nenhum consenso estrutural mudou. Mudaram T10→T11/Monza
(ambiguous → insufficient_support), T2→T3/Austrália (18 → 19 pilotos), 80
decisões por volta (67 abstenções → separate; HAM8 T6→T7 join 0,60 s → separate
3,20 s; join falso HAM11 T10→T11 → sem intervenção; 11 sem intervenção →
insufficient_data) e medianas (ex.: ponte T4→T6/Austrália 6,76 → 6,08 s).
79 episódios tiveram pleno inicial aparado (14 com ≥0,75 s; máximo 10,72 s);
as contagens de episódios não mudaram.

Conferências da revisão, não persistidas em data:
- Recontagem independente: 2.667 decisões por volta, 1.048 durações, coberturas,
  freios, votos, estados e grupos iguais aos persistidos. Nenhum episódio elegível
  começa em pleno sem freio; nenhuma união no mesmo episódio tem pleno ≥0,75 s
  entre os anchors (antes, 1); nenhum sem intervenção tem throttle ≤85% a ±0,5 s.
- Cópia temporária dos dados: force gerou os 10 Parquets idênticos byte a byte.
  Margem exata 0,25/0,75 s: mesmos grupos nos dois circuitos; só T2/Austrália muda
  de estado (intermitente 9/19 em 0,25 s; 18/19 em 0,5; 19/19 em 0,75), sempre no
  grupo T1/T2. Monza T9 vai de 20/22 a 21/22 em 0,75 s; T10 continua passagem.
- Dados reais: a mudança de código invalidou os recibos sem force; nova execução
  fez skip nos três rounds. Na cópia, Interlagos regravou porque o caminho
  absoluto entra no fingerprint por uma mensagem de erro (cosmético).

Somente no notebook: sensibilidade 0,25/0,50/0,75/1/1,25/1,50 s, piso 3 e 1,
limites de consenso, estados de marcadores e margem em primeira ordem (reproduz
exatamente o persistido em 0,5 s; em 0,25 s estima T2 7/19 por não refazer o
fallback por mínimo). Estrutura estável até 1,25 s; em 1,5 s T12→T13/Austrália
fica ambiguous (10/19 separate, 52,63%; exploração ~47%). Monza mantém estrutura
em toda a faixa; adjacência diagnóstica T9→T10 fica ambiguous em 0,25/0,50 s.
Ignorar quedas rasas não mudou votos/consensos; reaplicar a regra antiga de
cobertura só reduz pilotos/voltas elegíveis. Mudanças de estado que exigissem
novas pontes necessitariam nova execução.

Notebook comparativo `notebooks/step_5_3a_corner_complexes.ipynb`: reexecutado
após a revisão (14 células de código, 7 figuras inspecionadas, sem erros). Confere
proveniência, agregação, 1.172 sequências e 1.434 episódios no raw (848 iniciados
por freio), 7 ligações via mínimo, 67 separações com defeito em outro trecho e o
início dos episódios. Snapshot confirmou 272 arquivos raw/processed intactos
durante a execução. Nenhuma suíte de testes foi criada; Ruff check/format passou.

Idempotência na entrega do Codex, em cópias temporárias: alteração de parâmetro e
de recibo-fonte invalidou; saída corrompida foi regenerada. Ausência/corrupção de
circuito produz partial com saídas vazias tipadas; qualidade car stale causa
abstenção; identidades inválidas/duplicadas são rejeitadas com registro.
Fingerprints incluem fontes, recibos, implementação 5.3A e helpers reutilizados.

Pendências de baixa prioridade (não são ordens): consolidar as constantes de
versão (parameters.py, analysis.py e b"1" em observation_schema.py); retirar o
caminho absoluto do fingerprint de fontes ausentes; candidate_pool_limited e o
teste de entorno ±0,5 s continuam bloqueando anchors de forma conservadora.
README atualizado. Implementação do Codex e correções da revisão versionadas
juntas no commit `5.3A: corner complexes + review fixes`. A generalização em
Suzuka e Austin foi feita depois (seção acima). Não foram implementadas
delimitação física ou tipologia.

## Organização dos notebooks (2026-11-11)

Os oito notebooks foram separados por circuito e ano em `notebooks/australia_2026/`
(quatro), `notebooks/brasil_2026/` (um) e `notebooks/monza_2026/` (três), mantendo
os nomes dos arquivos. Links do README e deste contexto, árvore de diretórios e
exemplos opcionais de exportação de figuras foram atualizados.

Conferência manual: os oito notebooks encontram a raiz a partir das novas pastas;
lógica das células, metadados e saídas salvas foram preservados. Referências locais
válidas e Ruff aprovado. Não houve reexecução integral dos notebooks nesta mudança
de organização, nem alteração dos dados ou do pipeline.

## Validação ponta a ponta — Austrália 2026, Q (2026-11-11)

Executado o fluxo existente, sem alterar algoritmos, parâmetros, schemas ou
seleção científica: coleta de Q por nome Australia (round 1) → qualifying_laps →
coleta seletiva de telemetria → 4.1 → 4.2 → 5.1 → 5.2.
A primeira coleta salvou 14 marcadores sem Distance; depois da coleta push, foi
chamado collect_circuit(load_session(2026, 1, "Q", telemetry=True)), usando os
coletores existentes e o cache da sessão, para completar 14/14. collect_event sem
force atualizou a cobertura no manifesto. Essa Distance não entrou na análise espacial.
A autenticação permaneceu delegada ao FastF1/configuração local, sem expor credenciais.

Saídas persistidas em season=2026/round=1:
- 353 linhas raw e processed, 163 válidas, 101 push laps de 19 pilotos.
  Raw contém 20 pilotos; VER tem duas linhas e zero push. FastF1 informou ausência
  de voltas de STR/SAI; nenhuma linha foi fabricada. DRY inferido pelos compostos,
  sem rainfall disponível. Todos os segmentos Q1/Q2/Q3 determinados.
- 101 Parquets seletivos, todos com car e pos, sem arquivos fora da seleção.
- 698 frenagens: 679 complete/19 incomplete.
- 3.154 eventos de acelerador: 1.075 reduções, 1.101 recuperações, 656 coasting,
  322 overlaps; 3.071 complete/83 incomplete. Os 322 overlaps têm associação
  única à frenagem; 114 não contêm amostras acima do threshold operacional.
- 1.414 anchors (101×14): 1.143 mapped/271 ambiguous; nenhum unmapped, inversão,
  empate ou amostra compartilhada na escolha ordenada. Distância mediana
  marcador–anchor 3,218 m, p95 10,035 m, máximo 43,285 m (OCO7/T8).
  22 anchors com gap e quatro com distância de aviso >25 m.
- 1.459 mínimos: 757 prominent, 470 weak, 232 sem classe; 1.202 complete e
  257 incomplete (25 internos por confirmação). Todos os prominent são complete.
  EventContextStatus: 1.358 available/101 partial; todos os contextos-fonte válidos.
  Prominent+complete por volta: 4:1 volta, 5:2, 6:8, 7:44, 8:32, 9:9, 10:5.

Qualidade persistida:
- Um trecho invalid em RUS13, 39,168–40,168 s, cinco amostras,
  Speed325/RPM11182/nGear8, com freio e throttle104. Nenhum unconfirmed.
- 28 saltos implausíveis em 13 pilotos, entre −250 e +184,028 m/s².
  Não se decide qual extremo está errado. Casos HAD2/HAD5 foram inspecionados.
- frozen_car_channels em dois freios e dois overlaps de RUS13;
  throttle_above_100 em um freio e um overlap de LAW7.
- Status partial nas 4.1/4.2 decorre dos avisos de qualidade, sem errors por volta:
  64 voltas com gaps car, 60 com gaps pos; 732 eventos throttle de uma amostra.
  A detecção vigente foi preservada.

Diagnósticos somente em memória, nos novos notebooks:
- 738/757 prominent+complete com ciclo compatível (97,49%), também ao excluir
  eventos com tokens de qualidade. Exceções: 16 pleno acelerador observado,
  dois gap, um salto. São grupos diagnósticos, não causas físicas comprovadas.
- 48 ciclos exploratórios de freio/recuperação sem prominent+complete:
  20 gap, seis salto, dois freio a pleno (pendência), 20 outras causas.
- Distribuição interna: <8:432; [8;25):195; ≥25:600. A faixa intermediária
  representa 15,9% dos 1.227 candidatos internos; a lacuna de Monza não se repete.
  Mantido o padrão 10 para validação, não certificado como universal.
  Sensibilidade 3/5/10/15/20 filtra proeminências persistidas sem recalcular status.
- 19 pares de mínimos iguais separados por subida <10; 15 frenagens sem tokens
  com freio somente a throttle ≥98%. Pendências descritivas, sem novas exclusões.
- Cobertura por piloto/região em k/N, usando início do platô em intervalo
  semiaberto e freio ligado sem tokens de exclusão. Regiões não são curvas.
- Mapas/velocidade/distâncias de LEC23 e HAM24 (melhores push laps dos pilotos);
  5.1 também NOR25. LEC23: 12 candidatos, nove distâncias ao anchor disponíveis.
  HAM24: T1/T2 mostra dois mínimos iguais, ambos com proeminência alta pela regra
  de igualdade. Isso não prova duas curvas independentes. Distâncias exclusivamente
  XY observados/10; sem Distance, interpolação ou instante fictício de platô.

Notebooks próprios, offline e somente leitura:
1. notebooks/australia_2026/australia_2026_collection_selection.ipynb (5 células de código/3 figuras);
2. notebooks/australia_2026/australia_2026_step_4_events.ipynb (6/3);
3. notebooks/australia_2026/australia_2026_step_5_1_corner_mapping.ipynb (7/4);
4. notebooks/australia_2026/australia_2026_step_5_2_speed_minima.ipynb (16/12).
Total 34 células executadas e 22 figuras inspecionadas. Conferidos schemas, versões,
hashes de entradas/implementação, todos os anchors/candidatos/posições e associações.
A leitura Parquet normaliza list<item> para list<element> na 4.1/4.2; tipos e
metadados de versão são conferidos separadamente, sem mudar schemas.

Verificações manuais: processamento preservou os 231 arquivos raw, incluindo o
manifesto. Reexecução sem force fez skip em todos os cinco processadores, preservando
hash/mtime dos 254 arquivos raw/processed. Coleta base e 101 telemetrias fizeram skip
com carregamento de sessão bloqueado na conferência; só manifesto mudou para
registrar tentativas. Cada notebook preservou os 254 arquivos durante execução.
Os 200 arquivos preexistentes protegidos (dados de outros GPs, src/scripts e
notebooks anteriores) mantiveram hash/mtime. Snapshot temporário fora do projeto.
Ruff check/format aprovados nos quatro notebooks; nenhuma suíte foi criada.
README atualizado. Versionado no commit `notebooks migration`; sem implementação
da 5.1.1 ou 5.3.

## Etapa 5.2 — encerrada em 2026-11-11

Etapa encerrada e commitada com o ajuste fino abaixo, no commit
`5.2: speed minima + car quality tokens (4.1/4.2)`. O commit anterior,
`5.2: corner anchors`, contém a 5.1; o nome ficou trocado e não foi reescrito,
porque já estava publicado. Revisados `processing/speed_minima/{detection,context,pipeline}.py`
e `notebooks/monza_2026/step_5_2_speed_minima.ipynb`; criados o módulo compartilhado
`processing/telemetry/car_quality.py` e sua integração nos pipelines/CLIs de
freio/acelerador. Detecções 4.1/4.2 preservadas: somente EventLimitations muda.
Algoritmo/schema: freio 3/2, throttle 2/1, mínimos 1/1. CLI/uso no README.

### Ajuste fino após revisão (2026-11-11)

Uma revisão independente da entrega do Codex achou duas lacunas na marcação da
4.1/4.2 e um problema de leitura na cobertura. Corrigido no mesmo dia.

Mudanças de código:
- `car_quality.py`: `marking_interval` estende a borda externa desconhecida
  (início mais cedo/fim mais tarde) até a amostra car vizinha ao fragmento
  observado, se adjacente (sem gap). Antes, fragmentos censurados pelo throttle 104
  congelado começavam depois do trecho e escapavam do token (a regra antiga vinha
  do prompt: "primeira e última amostra observada"). A ligação da 5.2 continua com
  `event_interval` (fragmento observado).
- Token novo `throttle_above_100` (exclui de métricas): envelope com throttle >100
  fora dos trechos invalid. A auditoria persiste `throttle_above_100_samples` e
  `max_gap_seconds`; constantes `METRIC_EXCLUSION_TOKENS`/`INFORMATIVE_TOKENS`.
- 5.2: `load_context_source` exige nos recibos da 4.1/4.2 os mesmos parâmetros e o
  mesmo hash de `car_quality.py`; divergência deixa o contexto stale (`null`).
  Helper `car_quality_parameters`. `methodology`/`quality_policy` em português.
- Versões mantidas (freio 3/2, throttle 2/1, mínimos 1/1), pois nada foi publicado;
  o hash de `car_quality.py` nos fingerprints invalidou as saídas automaticamente.

Persistido em Monza 2026/round13/Q (comparado com backup fora de data):
- 4.1: 675 eventos; todas as colunas exceto EventLimitations idênticas; tokens só
  acrescentados. +3 `throttle_above_100`: COL8 ev3 (já congelado), BOR5 ev1
  (4 amostras freio+104 a 254 km/h no início da volta, 0,68 s, curtas demais para
  a regra de trechos; origem do salto +91,7) e STR5 ev1 (2 amostras freio+104).
  Totais: 18 `frozen_car_channels`, 3 `throttle_above_100`.
- 4.2: 2.356 eventos, idem; +9 `frozen_car_channels` em fragmentos
  `start:invalid_throttle` logo após o trecho (GAS2/8/14/17, COL2/17, SAI5/8/14),
  todos incomplete. Total 14 (5 pelo fragmento observado, 9 pela vizinha da borda).
  Em ALB2 o ciclo de acelerador de Roggia não existe na 4.2 (100 → 104 congelado
  → 100); essa perda só aparece na cobertura.
- 5.2: Parquet idêntico (1.279 linhas), contextos available; 8 amostras throttle
  >100 fora dos trechos (COL8 1, BOR5 4, ALO2 1, STR5 2).
- Nova execução: skip nas três etapas sem mudar hash/mtime. Round 20 regenerado
  (vazio, success). 133 arquivos de raw, qualifying_laps e corner_mapping com hash
  idêntico ao anterior.

Em memória no notebook (sem regra persistida):
- **Pendência — freio só a pleno acelerador:** 6 frenagens complete com freio
  ligado apenas a throttle ≥98%, em amostra única e sem desaceleração clara:
  LEC5 ev1 (4,394 s), VER5 ev6 (45,409 s, acelerando 202→222), SAI8 ev3 (26,517 s),
  ALO5 ev3 (28,394 s) e ev9 (70,275 s), PIA2 ev7 (68,481 s). Forte suspeita, não
  prova. O ponto de frenagem deve usar a frenagem principal do complexo (maior
  queda de velocidade), não o primeiro evento: ALO5 ev3 precede a frenagem real
  de Roggia (29,434 s) em 1,04 s.
- **Empate de mínimos:** a busca só para em valor estritamente menor; mínimos
  iguais separados por pico abaixo do limiar recebem a mesma proeminência, e um
  quase-empate seria tratado de forma mais restritiva. Único caso: LIN2 em Roggia,
  113 (31,779 s) → 119 → 113 (32,259 s), proeminência 190 nos dois. A 5.3 deve agrupá-los.
- **Cobertura refeita:** cada vale entra só na região que contém o início do
  platô (antes, platôs que atravessavam um anchor eram descartados, ex.: HAM2 e
  HAM11); heatmap em fração k/N. O vale principal da primeira chicane fica depois
  do anchor T2 em 59 voltas, antes em 20 e atravessa em 14: as colunas não são
  curvas, e zeros em T3→T4/T9→T10 são regiões sem frenagem. T4→T5 inalterado.

Regras atuais (substituem a versão inicial da 5.2):
- Trechos Speed/RPM/nGear idênticos em ≥5 amostras/≥1 s, sem gap >1 s.
  Invalid exige freio com Speed>0, throttle>100 ou salto implausível na saída;
  sem evidência, unconfirmed. Pedais não entram na igualdade, XY não entra na regra.
- Aceleração implícita >35 ou <−100 m/s² entre amostras válidas consecutivas
  marca salto. Na 5.2, invalid é excluído; salto separa, preservando as duas
  observações. Unconfirmed permanece com aviso em janelas intersectantes.
- Bordas exigem vizinha maior; platô único não gera candidato. Vale interno
  fica incomplete quando a busca chega a defeito e o desnível desse lado é <10.
  Borda de volta apenas limita a proeminência. Flags identificam lado e motivo.
- Limiar padrão 10 km/h; classes prominent/weak/null, status complete/incomplete.
  Sem suspect. Platôs, índices raw e vizinhas observadas permanecem explícitos.
- Contexto partial por vale: fallback ligado ou evento sem intervalo na volta,
  mantendo semântica null/[] para fonte ausente/stale. Anchors em trecho invalid
  recebem anchor_during_frozen_car_data:previous/next/within; 5.1 não foi alterada.
- 4.1/4.2 usam envelope de marcação fechado (borda externa desconhecida inclui a
  vizinha car adjacente): frozen_car_channels e throttle_above_100 excluem o evento
  de métricas; constant_motion_channels é informativo. Não mudam limites,
  contagens, status, posições ou associações. Parâmetros e hash de qualidade
  integram fingerprints; a 5.2 exige os mesmos nos recibos de eventos.
Todos os limiares são operacionais, calibrados inicialmente em Monza 2026,
configuráveis e a reavaliar por circuito; passar não certifica correção física.
Sem interpolação, suavização, resampling, Distance ou reconstrução do raw.

Persistido em Monza 2026/round13/Q: 96 push laps, 1.279 candidatos, 550 prominent,
549 weak, 180 sem classe; 1.068 complete, 211 incomplete. Antes: 1.436 candidatos,
640/474/322 por classe; 1.101 complete, 321 incomplete, 14 suspect.
31 internos incomplete por confirmação (nenhum prominent); dois segmentos de
platô único e 178 bordas sem vale não geram candidato. Contexto partial: 626→68.
Prominent+complete por volta: 4 em 2 voltas, 5 em 23, 6 em 70 e 7 em 1.
Brasil/round20 também atualizado: zero linhas, schema tipado.

Auditoria persistida: 19 trechos constantes, 18 invalid e 1 unconfirmed (PIA2,
3,800–5,160 s, 330 km/h). Os 15 invalid de Roggia: COL2/5/8/11/14/17,
GAS2/8/14/17, SAI2/5/8/14 e ALB2; outros três na reta (PIA9, dois ALO5).
Todos os invalid têm freio e throttle>100; 14 também salto na saída.
SAI2 agora começa em 27,151 s (25 amostras, 6,68 s), abrangendo o trecho antigo
de 21 amostras/5,44 s que exigia também pedais iguais.
17 saltos: 14 na saída de trechos inválidos e três fora deles:
BOR5 0,801→1,001 s, 254→320 (+91,67 m/s²);
ALO2 65,899→66,059 s, 266→289 (+39,93);
COL17 31,381→31,821 s, 305→127 (−112,37).

Casos conferidos no raw/Parquet: COL2 118 km/h em 31,661 s permanece
weak/incomplete, unconfirmed:left:frozen_car_channels. COL17/SAI2/ALO2 ficam
bordas incomplete sem classe. BOR5 tem salto auditado; PIA2 não perde amostras.
LEC17: 83 em 11,935 (prom5, weak) e 74 em 13,255 (prom247, prominent);
HAM14: 80 em 12,013 (prom1, weak) e 71 em 12,973 (prom252, prominent);
os quatro complete, ligações a eventos inalteradas contra o backup.
Throttle reaplicado ~51%/29%; em HAM a subida de 1 km/h abrange 360 ms.
Classe não deve ser interpretada como estilo. Overlap2 de LEC existe no Parquet,
mas tem zero amostras operacionais >10%; residual 1–2% não prova overlap operacional.

Antes da regeneração, oito Parquets/JSON foram copiados para pasta temporária
fora de data, sem commit. Regeneração sem force: 4.1→4.2→5.2 invalidada automaticamente.
Comparação integral: 675 eventos de freio e 2.356 de throttle iguais em todas
as colunas exceto EventLimitations, schemas iguais e antigos tokens preservados.
419 overlaps com associação única. Nessa primeira regeneração, frozen_car_channels:
18 freios (ALB1, ALO2, COL6, GAS4, PIA1, SAI4) e cinco throttle (ALO1, COL2, SAI2);
o ajuste fino acima elevou o acelerador para 14 e acrescentou 3 throttle_above_100.
Zero eventos com constant_motion_channels: nenhum envelope intersecta PIA2.
Por piloto/região, tabelas completas no notebook. Nova execução confirmou skip
sem mudar hash/mtime. Sem mudanças em raw/cache, qualifying_laps ou corner_mapping.

Conferências somente em memória no notebook, não novas colunas:
- Nos congelamentos de Roggia, 2–13 repetições XY corroboram o defeito.
  Anchors T4/T5 podem continuar mapped; não foram corrigidos (pendência 5.1.1).
- Throttle104 dentro dos trechos: 285/293 (274 Roggia + 11 reta), em vez de ~280.
- Frenagem principal provisória: maior limite mínimo de duração por volta entre
  inícios T3/T6. Nos 15 marcados, mínimo 3,24–5,84 s, máximo 3,80–6,48 s.
  A estimativa 3,2–5,8 era do mínimo, não do máximo. Nos 81 restantes, máximo
  1,00–3,439 s, mediana 2,60; gaps/fragmentos impedem comparação de desempenho.
- Cobertura por piloto/região entre anchors: vale complete (na região do início
  do platô) com freio ligado sem tokens de exclusão. T4→T5: GAS2/6, COL0/6, SAI1/5,
  ALB0/1. Colunas não são curvas (ver ajuste fino). Denominadores incluem todas as
  push laps; tabela completa no notebook.
- Curva Grande: 95/96 voltas, 77 complete e 18 incomplete; proeminência 1–8,
  mediana 5, Speed 281–305, throttle mínimo válido 99–100 em janela ±1 s.
  O recorte inclui weak/incomplete, mais amplo que a estimativa 287–301.
  Sem freio nos 77 complete. Em SAI8 (incomplete), a única amostra de freio
  (26,517 s) está a 100% de acelerador, sem desaceleração, 0,9 s antes do
  congelamento: pendência de freio a pleno acelerador, não frenagem confirmada.
  Não generalizar ausência de freio às 95. Causa indeterminada:
  carro/pista/energia/aero/telemetria.
- Histograma interno atual: <8:546, [8;25):10, ≥25:543. Sensibilidade 3/5/10/15/20
  filtra proeminências persistidas; não recalcula confirmação/status por limiar.
- Ciclo temporal compatível em 550/550 prominent+complete (100%), também sem
  eventos com tokens de exclusão. Zero órfãos nessa população. Dos 29 ciclos
  exploratórios de freio/recuperação sem prominent+complete: 10 invalid, 16 gap e
  3 toques curtos de freio com acelerador parcial (BEA14 ev8, OCO5 ev3, OCO8 ev4:
  uma amostra de freio a 49–72%). Os freios da pendência não formam ciclo.
- Mapas: todos complete (weak visíveis) e só prominent; tabelas de consecutivos.
  Distâncias XY observadas/10 em metros, não percorridas. Representante de platô
  usa par observado car/pos mais próximo; sem instante central inventado.
  Dispersão observada não garante intervalo físico; cobertura ruim/|Δt|>150 ms
  deixa distância nula. LEC M4→M5: 27,866 m e Δt car 1,320 s, sem mudança.

Validação (após o ajuste fino): Ruff check/format em src, scripts e notebooks.
Notebook reexecutado offline pelo jupyter_client do venv (nbconvert não está
instalado): 22 células de código e 16 figuras, sem erro e sem coleta/FastF1/cache,
rede externa ou escrita em data. A célula final confirmou 141 arquivos raw/processed
com hash/mtime inalterados durante a execução. Na entrega do Codex, 155
entradas/arquivos protegidos também haviam sido preservados.
Sem suíte de testes. A 5.3 não foi iniciada. Sugestão ainda não decidida:
fazer a 5.1.1 (anchors T4/T5 em voltas com XY congelado) antes da 5.3, porque a
5.3 é a primeira etapa que agrupa vales por região entre anchors. As pendências
não são ordens de implementação.
Futuras comparações entre companheiros devem informar cobertura de voltas e
regiões utilizáveis por piloto, sem tratar região provisória como complexo final.

## Estado local: limpeza e novos dados

Em 2026-10-14, a pedido explícito do usuário, os dados foram limpos para permitir
novos testes desde o início. Foram removidos 266 arquivos: 244 em `data/raw`
(incluindo o manifesto), 2 em `data/processed`, 19 em `data/cache` e 1 em `logs`.
As pastas de cache, raw, processed, features e logs foram recriadas vazias.
A conferência final encontrou zero arquivos em `data` e em `logs`.

Código, configurações, ambiente virtual e histórico Git foram preservados.
A tarefa de limpeza terminou sem nova coleta. Posteriormente, ao iniciar a
Etapa 4, já existiam novos dados de Monza 2026, round 13, Q: 307 voltas
processadas, 96 push laps de 22 pilotos e 96 Parquets de telemetria.
Não foi feita coleta durante a Etapa 4; foram consumidos esses arquivos locais.
Os eventos da Etapa 4 foram atualizados pela Etapa 4.1 em 2026-11-09, mantendo
as mesmas detecções no schema versão 2, com 32 colunas e listas de posições.
Em 2026-11-09, a Etapa 4.2 acrescentou 2.356 eventos de acelerador/condições
dos pedais, com schema próprio de 58 colunas, sem regravar os resultados de freio.
As validações anteriores à limpeza, inclusive Monza 2024, continuam históricas;
seus arquivos não foram restaurados nesta tarefa.

## Objetivo e preferências

O objetivo científico principal do TCC é **identificar, caracterizar e comparar
estilos de pilotagem na Fórmula 1**, principalmente em diferentes tipos de curva.
Previsão de desempenho entre companheiros será
uma aplicação secundária, com avaliação de incerteza. A direção metodológica
atual é orientada a eventos nas amostras originais, sem normalização e
reamostragem global a cada 5 metros.

O desenvolvimento ocorre por etapas. O usuário prefere estrutura simples,
explicações em português e, por enquanto, nenhum teste automatizado ou smoke
test. A validação é manual; Ruff permanece como ferramenta opcional de estilo,
imports e formatação.
Em 2026-11-10, o usuário solicitou explicitamente um notebook de testes visuais;
foi criado como inspeção manual, sem introduzir uma suíte automatizada.
A partir da Etapa 5.1, cada nova etapa de implementação deve incluir notebook
próprio de validação, com nome associado à etapa, dados reais, integridade,
resultados concretos, visualizações pertinentes e limitações. Deve ser documentado,
reexecutável e independente da execução do pipeline, sem alterar raw/processed,
coletar dados ou duplicar a implementação. Execute quando houver suporte e
registre impedimentos reais; notebooks não substituem auditoria dos arquivos.
Não se exigem notebooks retroativos nem testes automatizados.
Em 2026-11-12, o usuário pediu que as visualizações priorizem companheiros de
equipe: NOR–PIA (McLaren), RUS–ANT (Mercedes) e HAM–LEC (Ferrari). Ao escolher
pilotos e voltas de exemplo, mostre os dois pilotos de um desses pares, quando
houver dados utilizáveis. Outros pilotos entram só quando o caso exigir, como um
congelamento ou evento específico. Vale daqui em diante; os notebooks já
existentes não foram alterados.

## Histórico das decisões

1. Foi construída a infraestrutura de coleta, cache oficial FastF1,
   armazenamento Parquet/JSON, manifesto, logs e CLI.
2. A pedido do usuário, foram removidos a suíte de testes, o script de smoke,
   suas dependências e os artefatos relacionados. Não os recriar por padrão.
3. Foi corrigido o skip de circuitos com `Distance` incompleto: uma coleta
   posterior com telemetria pode melhorar somente o circuito sem force global.
4. A completude passou a exigir distância válida em todas as curvas. A proteção
   impede substituir o circuito por outro com cobertura pior, inclusive com
   `--force`; o manifesto registra quantidade e percentual de cobertura.
5. Foi implementada a preparação local das voltas de classificação em um módulo
   separado, preservando todas as linhas e acrescentando flags e motivos.
6. Na implementação inicial, foi identificado que o raw não persistia os limites
   de Q1/Q2/Q3. A classificação ficava desconhecida por falta desses metadados.
7. Este resumo e `AGENTS.md` foram criados para facilitar a continuidade entre
   conversas, sem depender exclusivamente do histórico da aplicação.
8. A coleta de Q passou a persistir cortes do timing/status e a enriquecer JSON
   antigo sem force. Monza 2024 foi atualizada e reprocessada localmente: agora
   há 80 candidatas e 75 push laps efetivamente salvas. O processador não mudou.
9. Foi implementada a coleta seletiva de telemetria, consumindo exclusivamente
   IsPushLap do processed. Monza 2024 agora tem car/pos para suas 75 push laps.
   A coleta genérica permanece disponível, e nenhuma seleção científica mudou.
10. Em 2026-10-14 foi implementada a Etapa 4: validação temporal, detecção de
    episódios de frenagem e associação a posições observadas. Monza 2026 tem
    675 episódios salvos; nenhuma seleção, arquivo raw ou manifesto foi alterado.
11. Em 2026-11-09, a Etapa 4.1 substituiu a saída de 73 colunas por 32, com
    janelas before/inside/after em listas nativas Parquet. Detector, critérios
    científicos, status dos episódios e validação dos relógios foram preservados.
12. Em 2026-11-09, a Etapa 4.2 acrescentou reduções, recuperações, overlaps e
    candidatos a coasting. As reaplicações preservam modulações/interrupções
    e intervalos de TimeToFullThrottle, independentemente de frenagem. O matcher
    de posições passou a aceitar nomes de transições, mantendo o padrão de freio.
13. Em 2026-11-10, foi criado e executado um notebook local de Leclerc, volta 17,
    com mapa de velocidade e os pontos de curvas do circuito. Não foi implementada
    a associação de eventos a regiões de curva da Etapa 5.
14. Em 2026-11-10, a Etapa 5.1 persistiu âncoras espaciais observadas dos marcadores
    nas push laps, com correspondência ordenada e notebook próprio executado.
    Não detecta mínimos de velocidade, ápices ou fronteiras de curva.
15. Em 2026-11-12, ficou decidido com o usuário, para a etapa 6, que comparações
    entre companheiros só usam regiões em que cada piloto tem pelo menos 2
    passagens utilizáveis. Suzuka entra como circuito complementar, por causa dos
    canais do carro congelados (detalhes na seção da 5.3B).
16. Em 2026-11-12, a Etapa 5.4 associou eventos e mínimos às passagens da 5.3B
    pela junção com os episódios da 5.3A, com ambiguidades explícitas (Austin) e
    qualidade separada da associação. Mínimos de passagens com intervenção
    indeterminada não são atribuídos; ficam com a passagem como candidata.
17. Em 2026-11-12, a Etapa 6 extraiu oito features por passagem, com status, brackets
    e ausências explícitas, sem normalização. Ficou decidido com o usuário: tirar a
    redução de velocidade, trocar o mínimo da janela local pela velocidade no anchor,
    usar `BrakeObserved` em três estados por passagem (taxa só agregada), deixar o
    alívio só sem freio e a duração operacional só como contexto.
18. Em 2026-11-13, a Etapa 7A categorizou os 43 registros por velocidade com
    K-Means 1D (k=3 escolhido entre 2 e 5, por interpretação e silhouette próximo
    do máximo), sem scaler, com limites aprendidos e marcação de fronteira. O
    scikit-learn entrou como extra `ml`.
19. Em 2026-11-13, a pedido do usuário, a temporada 2026 inteira (rounds 1–20) foi
    coletada e processada até a Etapa 6: 17 circuitos utilizáveis. Madri e Kuala
    Lumpur não têm marcadores; São Paulo não tem push laps. O K-Means com todos os
    circuitos foi testado só em memória; o modelo persistido da 7A continua com 4
    circuitos.
20. Em 2026-11-13, a 7A passou à versão 2. Rounds sem contribuição comprovada
    (sem marcadores ou sem push laps) deixaram de bloquear o treino. O modelo
    persistido passou a usar os 17 circuitos com k=5, escolhido pelo usuário,
    documentado em `notebooks/step_7a_k5_vs_k3.ipynb`. A categoria alta (pé
    embaixo) deve ficar fora do GMM ou ser tratada à parte na 7B.
21. Em 2026-11-13, o GMM foi descartado para a 7B, por decisão do usuário: os
    testes em memória mostraram componentes que só modelavam dispersão e cauda e
    nenhum grupo nos perfis de piloto. A 7B passou a comparar companheiros nos
    mesmos complexos, com diferença pareada, um classificador logístico por par
    (validação por round e permutação em blocos), freio × alívio e
    sensibilidades. Resultado: 10 de 11 pares distinguíveis. A análise F usa as
    categorias do K-Means para mostrar que, na maioria dos pares, tirar uma
    categoria do treino não reduz de forma relevante o AUC (sem provar
    equivalência), com HAM–LEC como exceção.
22. Em 2026-11-14, a análise G testou a robustez da 7B aos intervalos de amostragem
    das features. Os resultados resistem a erros aleatórios e a vieses comuns; no
    pior caso, com erros opostos entre companheiros, nenhuma diferença se
    sustentaria. Os quatro pares mais distinguíveis ficam acima do acaso em todos
    os sorteios.
23. Em 2026-11-16, a pedido do usuário, foi criado um notebook didático que executa
    toda a pipeline numa cópia temporária do raw, com explicações, dicionários de
    variáveis, validações, 28 figuras com legenda e glossário. A execução reproduziu
    byte a byte todos os arquivos de dados do projeto, sem alterá-lo.
24. Em 2026-11-17, foi criada uma versão resumida desse notebook, sem glossário, com
    exemplos concretos de dados inválidos ou limitados, a figura de consenso refeita,
    as famílias de status das features e a definição detalhada do início da
    intervenção.
25. Entre 2026-11-24 e 2026-11-28, começou a redação do artigo do TCC (capa e
    introdução, com quatro revisões), fora do repositório. Ver a seção "Redação do
    artigo do TCC".
26. Em 2026-11-28, a pedido do usuário, foi criado o `requirements-lock.txt` com as
    versões exatas do ambiente das execuções verificadas. Ver a seção "Ambiente exato
    registrado".

## Estado implementado

- Python 3.12; layout `src/`, instalado com `python -m pip install -e .`.
- Dependências: FastF1 `>=3.9.2,<3.10`, pandas `>=2.2,<3`, pyarrow `>=18,<24`.
  Atualização em 2026-11-10 para suportar a autenticação oficial; os resultados
  históricos com 3.8.3 mantêm sua proveniência, sem regravação.
- `scripts/collect_data.py` chama `f1_analysis.cli` e a pipeline de coleta.
- `collection/` contém coletores de sessão, voltas, telemetria e circuito,
  além de pipeline e manifesto.
- `collection/authentication.py` carrega as variáveis oficiais do ambiente ou
  `.env.local`; `scripts/authenticate_f1.py` verifica/obtém token. As coletas
  genérica e seletiva configuram essas variáveis antes do acesso ao FastF1.
- `collection/qualifying_segments.py` concentra extração e validação dos limites
  de Q, incluindo o adaptador isolado ao atributo privado do FastF1.
- `processing/qualifying_laps.py` implementa a preparação de Q.
  `processing/cli.py` recebe os argumentos de `scripts/process_qualifying.py`.
- `processing/corner_mapping/` implementa a Etapa 5.1: `marker_matching.py`,
  `pipeline.py` e `cli.py`; entrada `scripts/map_corner_anchors.py`.
  Usa apenas seleção, circuito e telemetrias locais, sem FastF1/cache/rede.
- `processing/telemetry/` contém `temporal_validation.py`, `braking_events.py`,
  `position_matching.py`, `pipeline.py` e `cli.py`. A entrada é
  `scripts/process_telemetry_events.py`.
- `processing/telemetry/throttle_events.py`, `throttle_pipeline.py` e
  `throttle_cli.py` implementam a Etapa 4.2; entrada
  `scripts/process_throttle_events.py`. Compartilham seleção, validação temporal,
  matcher, escrita atômica e logging, sem novas dependências.
- `utils/push_selection.py` compartilha descoberta de rounds processed,
  normalização de identidade e validação/leitura da seleção com o coletor
  seletivo. A lógica anterior foi movida sem alterar critérios científicos;
  a dependência de FastF1 fica restrita à coleta.
- `collection/push_telemetry_collector.py` consome a seleção local e registra a
  coleta no manifesto. `push_telemetry_cli.py` recebe os argumentos de
  `scripts/collect_push_telemetry.py`, incluindo `--all` baseado no processed.
- `config/settings.py` centraliza caminhos e raízes alternativas.
- `utils/` fornece caminhos, escrita atômica e logging reutilizados.

| Pasta | Finalidade |
| --- | --- |
| `data/cache/fastf1` | Cache interno oficial, separado do dataset do TCC |
| `data/raw` | Dados preservados da coleta e manifesto |
| `data/processed/laps` | Voltas de Q com decisões metodológicas |
| `data/processed/events` | Eventos de freio/acelerador, com auditorias próprias por sessão |
| `data/processed/corner_mapping` | Âncoras observadas dos marcadores e auditoria própria |
| `data/features` | Reservada para etapas futuras |
| `logs` | Logs; processamento também usa `collection.log` |

Dados, cache, logs e ambiente virtual estão ignorados pelo Git. Esses dados
não acompanham automaticamente uma cópia apenas dos arquivos versionados.

## Etapa 5.1: âncoras espaciais dos marcadores

Implementada em 2026-11-10. Saídas por sessão em
`data/processed/corner_mapping/season=YYYY/round=RR/Q/`:
`corner_anchors.parquet` e `processing.json`. Algoritmo/schema versão 1; 27
colunas com listas Arrow explícitas, incluindo o nome nativo `element` das listas
Parquet para preservar igualdade de schema na releitura. Função pública
`map_corner_anchors()` e CLI `scripts/map_corner_anchors.py`, com season, round
ou all, force, project-root e parâmetros de correspondência.

Seleção continua exclusivamente no qualifying_laps.parquet, IsPushLap=True.
Reutiliza seleção e identidade existentes, escrita atômica, logging, paths,
validação temporal e struct de posições. Apenas pos participa da geometria;
car não define elegibilidade nem relógio. Índices são posições das linhas no
Parquet completo. SessionTime é canônico, Time relativo à volta é preservado,
Date é auditado quando disponível. Não há fallback temporal nesta etapa.

Elegibilidade: X/Y numéricos finitos, SessionTime/Time conhecidos e não duplicados,
Status=OnTrack. Duplicatas são excluídas por todas as ocorrências, com motivos
por índice. Retrocesso de SessionTime ou origens temporais contraditórias
inviabilizam a volta; não há ordenação corretiva, preenchimento ou deduplicação.
As vizinhas são sempre as imediatamente anteriores/posteriores no pos original,
mesmo que inválidas. A auditoria conta todas as observações e conserva os gaps.

Number/Letter definem ordem nominal crescente/lexicográfica, registrada e
conferida contra os timestamps. Marcadores inválidos ou duplicados mantêm linhas
inconclusivas e MarkerRowIndex. Distance e Angle não participam da associação.
Escala conferida no FastF1 instalado 3.9.2, core.Telemetry e _api.position_data:
X/Y em 1/10 m desde 2020. Conversão explícita hypot(dx,dy)/10; temporadas
anteriores são recusadas até validar sua escala. Não representa distância ao
ápice, distância percorrida nem erro absoluto de localização.

Padrões: até 5 candidatos por marcador, entre os mais próximos dentro de
d_min + 10 m. Programação dinâmica em DAG maximiza marcadores associados,
minimiza a soma de distâncias e desempata por índices. Arestas admitem índices
iguais, portanto não exigem um ponto distante para separar marcadores próximos.
Sem combinação ordenada, a linha permanece sem âncora. A escolha não expande o
conjunto de candidatos; truncamento por K é registrado.

Passagens forward/backward calculam o menor custo de um caminho que inclua
cada candidato, mantendo a cobertura ótima. Mais de um candidato com aumento
de custo total <= 2 m gera ambiguidade; o limite é operacional e configurável,
sem interpretação de confiança estatística. O aviso espacial padrão é 25 m,
o de gap é 1 s. Ambos geram ambiguidade, não falha fatal de execução. Amostras
compartilhadas e vizinhas incompletas/inválidas também tornam a escolha ambígua.

Estados: mapped (coerente nos critérios), ambiguous (escolha retida com
limitações), unmapped (sem associação ordenada no conjunto de candidatos) e
insufficient_data (marcador/trajetória/entrada inutilizável). Dados insuficientes
mantêm campos de âncora nulos. SelectionRow/MarkerRowIndex preservam a ligação
com entradas, inclusive rejeitadas. CandidatePositions conserva índices, tempos,
distâncias e aumentos de custo; null no custo significa cobertura ótima inviável.
AnchorPositions conserva before/anchor/after, RawRowIndex, SessionTimeSeconds,
LapTimeSeconds, X/Y/Z, Status, DeltaFromPreviousMs e Date original ISO. A primeira
diferença temporal da lista é nula. Não delimita um instante exato de passagem.

Proveniência: hashes de seleção, circuito, telemetrias relevantes e módulos
utilizados; versões de bibliotecas/algoritmo/schema; parâmetros; hash da saída;
auditoria por volta e qualidade por marcador/piloto. Skip exige fingerprint e
hash válidos e execução anterior sem falhas. Mudanças invalidam automaticamente;
force regrava. Qualidade não torna o comando uma falha; erros reais de entrada,
identidade, processamento ou escrita continuam identificáveis e retornam 1.
Escrita atômica por arquivo, sem transação conjunta; hashes detectam divergência
após interrupção. Um escritor por partição.

### Resultados persistidos e inspeção real

Monza 2026, round 13, Q: 96 push laps, 22 pilotos e 11 marcadores, Distance nulo.
1.056 linhas persistidas: **824 mapped, 232 ambiguous, 0 unmapped, 0
insufficient_data**. Todas possuem uma escolha, inclusive ambíguas. Zero
inversões finais e independentes; um empate temporal, duas linhas compartilhadas.
30.688 amostras pos auditadas, nenhuma excluída; 50 gaps > 1 s ao longo dos streams.

Mediana global 2,666743 m, p95 10,028677 m, p99 16,222566 m, máximo 57,689023 m.
Medianas T1–T11: 1,599; 1,457; 4,753; 1,985; 2,341; 3,480; 2,635; 3,009;
3,585; 4,683; 3,973 m. T3 tem maior dispersão central (p95 15,869 m).
O README/notebook apresentam quartis/percentis/extremos por curva.
225 linhas com alternativas plausíveis, 16 com faixa truncada por K, 9 com gap
local > 1 s e 4 acima do aviso de 25 m. Categorias sobrepostas. Maior gap local
1.319 ms (BOT2/T1 e PER2/T2); mediana do maior gap das vizinhas: 320 ms.

| Caso | Curva | RawRowIndex | Tempo de volta (s) | Distância (m) | Status |
| --- | --- | ---: | ---: | ---: | --- |
| LEC17 | T1 | 76 | 10,596 | 1,791431 | ambiguous |
| LEC17 | T2 | 97 | 13,075 | 1,664151 | ambiguous |
| HAM14 | T1 | 83 | 10,673 | 0,626578 | mapped |
| HAM14 | T2 | 102 | 13,233 | 2,602949 | mapped |

T1 reproduz as referências anteriores sem hardcode. LEC17 também admite a
posição em 10,856 s a 1,902777 m, aumento de custo apenas 0,111346 m, justificando
ambiguous. A associação ordenada mantém T1 antes de T2 nos dois casos.

SAI2/T4 e T5 compartilham raw 251 em 33,983 s, distâncias 7,471447 m e 57,689023 m.
O raw repete coordenadas perto da chicane por vários timestamps, depois salta
de X/Y=6742/14597 para 7689/15188 em 280 ms. Isso exige revisão do posicionamento;
não comprova corte de pista ou trajetória contínua entre os pontos. RUS7/T11,
ANT15/T8 e NOR9/T10 combinam distâncias >25 m com gaps >1 s. HAM14/T9 tem
21,670057 m e gap de 840 ms, ainda mapped por estar abaixo dos avisos: ler
métricas além do status é obrigatório para interpretação científica.

CLI executada com bloqueios de FastF1, rede, cache e escrita nas entradas.
Skip preservou hashes/mtimes. Force foi efetivamente executado; alteração da
margem de ambiguidade para 3 m invalidou sem force e produziu 720 mapped/336
ambiguous. Os padrões foram restaurados, retornando 824/232. `--all` também
gerou saída vazia com schema completo para Brasil/round 20: zero push laps,
sem inspecionar suas 24 telemetrias fora da seleção. Esses dois produtos estão
persistidos; a configuração de 3 m foi apenas uma conferência e não é a vigente.

Notebook obrigatório `notebooks/monza_2026/step_5_1_corner_mapping.ipynb` criado e executado:
integridade e hashes, conferência de todos os candidatos/âncoras/vizinhas contra
o raw, tabelas HAM14/LEC17, mapas individuais, zoom T1/T2, validação de ordem de
todas as voltas, boxplot e extremos por curva, inspeção de SAI2/BOT2/LEC17/BOT8.
As cinco figuras foram inspecionadas visualmente. Não executa nem reimplementa
o algoritmo; consome o produto persistido e os raw necessários. Novas observações
analíticas, como o salto espacial de SAI2, ficam no notebook/documentação e não
criam uma segunda classificação de produção. Nenhum exemplo de unmapped ou
insufficient_data ocorreu nos dados reais; os ramos não foram validados por
dados simulados. Não foi criada suíte nem script de teste.

Conferência final: notebook com 10 células de código executadas, zero erros e
cinco figuras incorporadas (~599 KB). O recorte SAI2 mostrou 13 repetições
consecutivas de X/Y e salto de 111,63 m em 280 ms. Durante o notebook, os 137
arquivos raw/processed conservaram hashes/mtimes. Comparação contra o início da
tarefa: **154 arquivos protegidos intactos**, incluindo raw/manifesto, seleções,
eventos de freio/acelerador, cache e os dois notebooks anteriores. Foram criados
somente os quatro produtos de corner_mapping (Monza e Brasil vazio) e o novo
notebook nesse conjunto de dados. Ruff check e format --check passaram nos novos
módulos/script/notebook; diff --check sem erros. AGENTS e README foram atualizados.

Há base observacional para começar o estudo da Etapa 5.2, condicionada à revisão
dos casos ambíguos/distantes, da amostragem e do posicionamento. Essa etapa não
foi iniciada: não há novos mínimos de velocidade, ápices, regiões de curva,
associações de eventos, features ou ML. O notebook anterior de Leclerc é protegido.

## Autenticação F1 TV e Brasil 2026 / Norris

Pedido de 2026-11-10: usar os scripts existentes para coletar o GP do Brasil e
replicar a análise visual para Norris. Foi assumida a classificação Q. O calendário
FastF1 identificou São Paulo como round 20, Q em 2026-11-07 e evento em 2026-11-08.

Primeira execução: `scripts/collect_data.py --season 2026 --event Brazil --session Q
--telemetry --drivers NOR`, ainda com FastF1 3.8.3. Retorno 1, status partial;
SessionInfo, timing, car e pos indisponíveis. Os quatro coletores registraram
DataNotLoadedError. Nessa tentativa, nenhum raw/processed do Brasil foi produzido;
manifesto e log registraram a tentativa. Consultas diagnósticas ao Index 2026 e
SessionInfo oficial retornaram HTTP 401.

A nota oficial do FastF1 3.9.0 confirma a exigência de F1 TV Access ou superior
e o suporte ao login. Fonte consultada:
https://github.com/theOehrly/Fast-F1/releases/tag/v3.9.0.
O projeto/venv foram atualizados para FastF1 3.9.2, faixa >=3.9.2,<3.10.
`configure_cache` usa agora `Cache.configure(cache_dir=...)`; o adaptador privado
de `_session_split_times` foi revisado contra core.py/_api.py de 3.9.2, preservando
sentinela e critérios. `pip check` passou.

O usuário autorizou explicitamente login sempre que necessário e pediu variáveis
de ambiente/função de autenticação. Foi implementado `collection/authentication.py`
e o comando `scripts/authenticate_f1.py`. `configure_authentication(Settings())`
carrega apenas `F1_USERNAME` e `F1_PASSWORD` de `.env.local`, com precedência do
ambiente existente, sem expansão de shell ou exposição dos valores. A função
`authenticate()` delega ao gerenciador nativo do FastF1 3.9.2, isolando o uso de
`internals.f1account`; importar o módulo não lê credenciais nem faz login.
`--force` permite renovação explícita; `--project-root` permite outra raiz.

As credenciais fornecidas foram configuradas somente no `.env.local` ignorado
pelo Git, sem incluir seus valores nesta documentação. `.env.example` contém
placeholders. Login real concluído com `Sign-in successful.`; uma segunda
verificação confirmou token válido e reutilizado. O token é mantido na pasta
do usuário pelo próprio FastF1. O carregamento de credenciais é integrado a
`configure_cache`, usado pelas coletas; a autenticação ocorre quando o FastF1
acessa a fonte, preservando uso do cache sem forçar login. Processamento e
notebooks permanecem locais e independentes da autenticação.

Execução autenticada de `collect_data.py --season 2026 --round 20 --session Q
--telemetry --drivers NOR`: retorno 0, success, 24 telemetrias salvas, zero falhas.
Persistidos session.json, 391 laps, circuit.parquet com 15 marcadores e Distance
em 15/15, além das 24 voltas de NOR. O manifesto registra as tentativas de coleta.
`process_qualifying.py --season 2026 --round 20` gravou 391 linhas no processed:
232 Q1, 119 Q2, 40 Q3; 141 com validade básica e zero push laps. Todas as linhas
são WET, excluídas por `wet_track`; a seleção atual exige pista seca.

A proposta inicial de escolher a melhor push lap não se aplica a essa sessão.
Para cumprir a inspeção visual, somente o notebook escolhe a menor LapTime entre
as voltas NOR com IsBasicValid=True, desempate por LapNumber: **volta 23, Q3,
1:27.470, INTERMEDIATE**. IsValidForAnalysis/IsPushLap continuam False. Não foram
alterados critérios científicos, nem gerados eventos de freio/acelerador do Brasil.

`notebooks/brasil_2026/norris_brasil_2026_velocidade_curvas.ipynb` foi executado com sete
células de código e duas figuras incorporadas, ambas inspecionadas visualmente.
Reutiliza o método de Monza: relógio SessionTime validado, nearest até 150 ms
apenas para cor, X/Y originais dos 15 marcadores. Usa 330 car e 334 pos; 305 pos
receberam velocidade, delta mediano 51 ms e máximo 150 ms; 303 segmentos
coloridos, 29 cinza e um descartado por gap pos de 1,06 s. Rotação de 90° apenas
visual, aplicada igualmente; Distance não entra nessa análise.

T1: recorte manual 4–8 s definido após inspecionar Interlagos. Mínimo observado
81 km/h em 7,212 s; vizinhas 82 km/h em 7,052 s e 83 km/h em 7,492 s, janela de
440 ms. Marcador raw X=−2393,436279, Y=−8518,955078 (1/10 m). Posições inside:
7,203 s, X=−2287/Y=−8501, distância 10,794 m; 7,403 s, X=−2244/Y=−8485,
15,325 m. Vizinhas externas: 7,023 s, X=−2326/Y=−8511, 6,790 m; 7,683 s,
X=−2186/Y=−8453, 21,767 m. Maior gap pos nessa janela expandida: 280 ms.
A posição observada mais próxima de T1 em toda a volta é anterior: 6,702 s,
X=−2376/Y=−8517, 1,755 m. As posições inside não coincidem com o marcador.
São distâncias de observações, sem garantia de todos os X/Y possíveis ou do
mínimo físico entre amostras; a janela pressupõe o vale observado.

Verificações manuais: login/reutilização do token, coleta e processamento reais,
execução do notebook com FastF1/rede externa e escrita nos dados bloqueados,
Ruff. Nenhuma suíte automatizada foi criada. Associações e tabelas são cálculos
em memória com resultados incorporados ao notebook; os novos Parquets são
somente os da coleta e da preparação de voltas. Monza não foi reprocessado.
Conferência final de integridade: os 105 arquivos protegidos anteriores
(dados de Monza e seu notebook, excluindo manifesto) conservaram os hashes.
Durante a execução do notebook de Norris, os 134 arquivos protegidos
(raw/processed incluindo manifesto e notebook de Monza) conservaram hashes e
mtimes. Conferência dos 51 arquivos compartilháveis, logs e JSON raw não encontrou
as credenciais nem o token; `.env.local` foi confirmado como ignorado pelo Git.

## Inspeção visual local: notebook de Leclerc, volta 17

Arquivo: `notebooks/monza_2026/lec_volta17_velocidade_curvas.ipynb`, criado a pedido do
usuário em 2026-11-10. Lê os Parquets locais de LEC/lap=17, season=2026,
round=13, Q, e `data/raw/circuits/season=2026/round=13/circuit.parquet`.
Inclui tabelas de marcadores/associação temporal e mapa de velocidade com
LineCollection/plasma, contorno e rótulos T1–T11. Notebook executado em kernel
da venv, com resultados e figura incorporados; imagem também inspecionada
visualmente. O extra opcional `notebooks` instala Matplotlib/ipykernel e já
foi instalado nesta venv. Selecione esse interpretador no VS Code e execute
as células em ordem; o README contém os comandos.

Reutiliza apenas a validação temporal do projeto. Para colorir a trajetória,
associa a cada posição a velocidade real mais próxima no relógio validado,
com tolerância de 150 ms. Registra índices raw, os dois tempos e seus deltas
na tabela `position_speed`, somente em memória. Essa associação não é uma
medição sincronizada e não foi incorporada às pipelines de eventos. Segmentos
retos ligam posições originais consecutivas; sua cor usa a associação da posição
inicial. Sem velocidade dentro da tolerância, ficam cinza; gaps pos > 1 s não
são ligados. Não há interpolação de canais, timestamps novos ou fechamento
artificial da volta.

Curvas usam os X/Y do Parquet, sem projeção na trajetória, ápices ou Distance.
Distance está nula nos 11 marcadores, sem impedir o mapa. Rotação de 90° é
somente visual, aplicada igualmente aos dois conjuntos, e pode ser zerada;
não é rotação oficial persistida. Angle desloca apenas os rótulos.

Conferência real: 307 amostras car e 311 pos; 286 posições receberam velocidade,
25 ficaram sem correspondência. Delta mediano 59 ms e máximo 140 ms; 285
segmentos coloridos, 25 cinza, nenhum descartado por gap/coordenadas. Faixa de
velocidade observada: 74–336 km/h. As quatro células de código executaram sem
erros, com FastF1/cache/rede externa bloqueados; Ruff passou. Todos os 105
arquivos raw/processed existentes conservaram hashes e mtimes. Nenhum Parquet
ou manifesto foi regravado. A exportação PNG é opcional, descrita no notebook;
o gráfico persistido nesta tarefa está na saída do próprio `.ipynb`.

### Conferência da T1: mínimo local de LEC17 e HAM14

Em 2026-11-10, a pedido do usuário, o mesmo notebook recebeu a comparação
apenas da T1, com tabelas e uma figura temporal/espacial para os dois pilotos.
Foram mantidos os resultados anteriores. O recorte manual 9,0–12,5 s seleciona
o primeiro vale local, conferido diretamente no raw; não constitui segmentação
automática da curva. Um recorte de toda a chicane mistura outro vale posterior.

Janela operacional do mínimo: amostra car imediatamente anterior até a posterior,
ambas com velocidade maior. Pressupõe que a queda/retomada observada represente
o vale local; mínimo físico e possíveis oscilações entre amostras são desconhecidos.
Usa o relógio comum validado, todas as posições inside, última before e primeira
after. As vizinhas externas são contexto fora da janela. Não usa nearest de
150 ms, interpolação, Distance ou inferência de ápice. Distâncias euclidianas
X/Y são divididas por 10 para metros, conforme unidades documentadas no FastF1
instalado; dados raw permanecem nas tabelas. Gráfico espacial usa eixos originais
relativos à T1, sem rotação; linhas entre pontos são apenas guias visuais.

T1 raw: X=−569,5805053710938; Y=8153,724609375.

- LEC17: 84/83/86 km/h em 11,775/11,935/12,135 s. Janela de 360 ms,
  gaps car 160/200 ms. Inside: 11,796 s (−380;8307), 11,936 s (−346;8313),
  12,116 s (−303;8321), distâncias 24,379/27,451/31,472 m ao marcador.
  Before: 11,616 s (−421;8295), 20,502 m; after: 12,356 s (−248;8339),
  37,113 m. Maior gap pos na janela com vizinhas: 240 ms.
- HAM14: 81/80/81 km/h em 11,773/12,013/12,373 s. Janela de 600 ms,
  gaps car 240/360 ms. Inside: 11,853 s (−303;8321) e 12,193 s (−260;8334),
  distâncias 31,472/35,824 m. Before: 11,573 s (−400;8302), 22,526 m;
  after: 12,553 s (−199;8373), 43,059 m. Maior gap pos: 360 ms.

Posições mais próximas da T1 na volta: LEC em 10,596 s, 1,791 m; HAM em
10,673 s, 0,627 m. Os primeiros mínimos locais observados ocorrem depois dessa
aproximação e suas janelas não contêm posições observadas junto ao marcador.
Isso não prova erro no marcador nem impõe limites matemáticos a todos os X/Y
entre amostras: CircuitInfo é anotação manual, sem garantia de mínimo/apex.
Conclusão restrita à T1 e às duas voltas; não generalizar para todos os eventos.

As seis células de código do notebook executaram, com dados locais e bloqueio
de FastF1/cache/rede externa. As figuras foram inspecionadas e Ruff passou.
Resultados calculados somente em memória e preservados nas saídas do notebook;
nenhum novo Parquet ou manifesto. Hashes e mtimes dos 105 arquivos existentes
raw/processed permaneceram iguais. Nenhum detector geral de curvas foi criado.

## Estado atual: Etapa 4.2, acelerador com schema e algoritmo versão 1

Implementação concluída em 2026-11-09 sobre os dados locais de Monza 2026,
round 13, Q. As novas saídas efetivamente persistidas são
`data/processed/events/season=2026/round=13/Q/throttle_events.parquet` e
`throttle_processing.json`. O README contém a definição completa dos eventos,
dicionário das 58 colunas, comandos, tabela dos 22 pilotos e exemplos reais.
Não foi feita coleta. Raw/manifesto, qualifying processed, braking Parquet
e seu `processing.json` permaneceram intactos.

### Decisões metodológicas da Etapa 4.2

- Configuração uniforme: próximo de zero ≤ 2%; full ≥ 95%; amplitudes mínimas
  de redução/reaplicação 10 pp; overlap operacional > 10%; gap máximo 1 s.
  São defaults operacionais, sujeitos a análise de sensibilidade, não verdades
  definitivas sobre técnicas de pilotagem. Nenhum threshold por piloto.
- Throttle válido é numérico, finito e entre 0 e 100. Dados inválidos/gaps
  interrompem episódios. Não há clipping, preenchimento, smoothing, resampling,
  timestamps artificiais ou Distance integrado. Brake desconhecido impede
  overlap/coasting naquele ponto, mas não movimentos válidos de acelerador.
- Reduções/reaplicações usam reversões cumulativas dos extremos observados;
  empates usam o último extremo. Pequenas oscilações e patamares integram o
  movimento. Uma reversão relevante preserva a redução intermediária e uma
  nova reaplicação, mesmo sem freio. Não se impõe um episódio por curva/chicane.
- A análise é retrospectiva: início é o par extremo/primeira mudança e
  `DetectionConfirmedCarRawRowIndex` é a amostra posterior que comprova a
  amplitude. O início não representa uma decisão disponível em tempo real.
  Extremo na primeira amostra de um bloco já em throttle parcial implica início
  desconhecido; somente sair de 0 numa subida ou 100 numa descida permite
  delimitá-lo nessa borda. A primeira amostra parcial permanece no corpo.
- `RecoveryExtent=partial/full_throttle` é separado do outcome
  `interrupted/full_throttle/incomplete`. Outcome incomplete indica fim
  desconhecido; EventStatus incomplete inclui também início desconhecido.
  Recuperação full termina no primeiro cruzamento do threshold; EventEnd
  guarda seus dois limites, sem campos redundantes.
- Cruzamentos sem reaplicação relevante delimitada são preservados com início
  nulo e `reapplication_not_delimited`. `FullThrottleStatus` distingue
  confirmed_samples (2+ observações), isolated (uma, seguida de valor inferior),
  unconfirmed_boundary (uma, sem dados posteriores suficientes) e not_reached.
  Contagem full pode avançar além da primeira amostra full que encerra o corpo;
  confirmação por amostras não demonstra continuidade física.
- TimeToFullThrottle usa max(0, EndEarliest − StartLatest) e
  EndLatest − StartEarliest, apenas na mesma retomada, com ambos os limites
  conhecidos e sem atravessar interrupções dos dados. São limites derivados,
  não uma duração exata ou intervalo de confiança. Menor valor não prova melhor
  saída de curva. Amplitude confirmada depois do cruzamento recebe flag própria.
- Overlap é Brake True e throttle válido > 0, inclusive residual de 1–2%.
  Estatísticas usam amostras, sem ponderação temporal. Contagens e maiores
  sequências acima de 10%/95% distinguem altos isolados dentro de sequências
  predominantemente baixas. Overlap não comprova intenção do piloto.
- Coasting é candidato observado com Brake False e throttle ≤ 2%; não prova
  técnica deliberada nem continuidade entre amostras. Pode coincidir com uma
  redução/reaplicação; os quatro tipos têm identidades independentes.
- Associação opcional ao freio usa identidade completa e relógio comum,
  exigindo um único intervalo observado de frenagem que contenha o overlap.
  EventNumber coincidente não é vínculo. Proveniência de braking é conferida;
  ausência/desatualização ou ambiguidade são registradas, sem associação forçada.
- `EventStartPositions`/`EventEndPositions` reutilizam as listas nativas
  before/inside/after e os status da 4.1, com todos os pontos originais dentro
  da janela, sem nearest. Schema explícito também cobre saída vazia. A única
  adaptação no código existente foi parametrizar nomes de transições em
  `position_matching.py`; o padrão continua BrakeStart/BrakeEnd.
- JSON próprio registra seleção/raw, hashes dos dois arquivos de freio,
  parâmetros, versões, qualidade por volta/piloto/sessão e janelas. Fingerprint
  e hash do Parquet controlam skip. Force substitui atomicamente cada saída
  de throttle; não regrava as saídas de freio. Nenhum score arbitrário de qualidade.

### Resultados persistidos e conferência manual da Etapa 4.2

96 push laps, 22 pilotos, **2.356 eventos**: 763 reduções, 784 recuperações,
419 overlaps e 390 candidatos a coasting. São 2.294 completos e 62 incompletos
(17 reduções, 30 recuperações, 13 overlaps, 2 coasting). Há 685 eventos de uma
só amostra no corpo: 90 reduções, 52 recuperações, 285 overlaps e 258 coasting.

Recuperações: 614 retornos observados a full, 163 interrompidas e 7 com fim
desconhecido. Dos 614 retornos, 577 têm múltiplas observações full e 37 são
isolados. **591 têm TimeToFullThrottle calculável**. Os demais 23 preservam o
retorno com início desconhecido: 14 ancorados em throttle parcial após
interrupção dos dados e 9 sem reaplicação relevante delimitada. Ao todo, 18
movimentos recebem `initial_partial_throttle`, incluindo quatro reduções.
Quatro casos têm `amplitude_confirmed_after_full_crossing`: GAS, volta 11,
evento 21; LEC, volta 11, evento 16; OCO, volta 2, evento 22; OCO, volta 5,
evento 25.

Qualidade car: 29.783 amostras, 29.490 throttles válidos, **293 valores de 104%**,
nenhum throttle ausente/tipo inválido, 65 gaps > 1 s. São 30.688 amostras pos.
Todos os relógios usam SessionTime validado. HAM 14/LEC 17 têm gap car mediano
240 ms e máximo 960 ms; os dados originais conservam intervalos variáveis.

Overlap: 736 amostras positivas, 308 > 10%. Faixas (0,2], (2,10], (10,95) e
[95,100]: 151/277/212/96, percentuais 20,52/37,64/28,80/13,04 sobre 736.
Todos os 419 overlaps têm associação única ao freio. Contagens por piloto
no README/JSON são descritivas; não normalizam quantidades diferentes de voltas.

LEC 17 e HAM 14 têm, cada um, 8 reduções, 8 recuperações, 7 overlaps e nenhum
candidato a coasting. LEC possui 37 amostras positivas, 13 > 10%; HAM possui
22 e 9, respectivamente. LEC, 8,735–11,495 s: dez amostras de 1% e duas
de 2%. LEC, 42,855–43,496 s: [100, 11, 14, 16], mediana 15%, média 35,25%;
apenas um ponto full durante overlap não caracteriza comportamento predominante.
O ponto anterior também tem acelerador alto, com Brake False: não foi rotulado
como ruído. HAM, 8,693 s: 99% isolado com freio; HAM, 28,094/28,294 s:
[99, 92]; HAM, 56,093–57,253 s: [99, 2, 2, 1, 3, 5]. Outros resíduos/valores parciais
foram conferidos no raw e constam no README.

TimeToFull, em segundos de volta: LEC 17/evento 5, início [12,575; 12,895],
retorno [15,095; 15,375], duração [2,200; 2,800]; gaps início/fim/interno
320/280/480 ms. HAM 14/evento 6, início [12,373; 12,693], retorno
[14,814; 15,094], duração [2,121; 2,721]; gaps 320/280/440 ms. Ambos completos,
com confirmed_samples. A redução HAM 14/evento 13 de 80→61% e a recuperação
seguinte 61→99% foram preservadas sem freio; LEC 17 também preserva 73→55%.
Não foram atribuídas curvas T1/T2 a esses movimentos.

Coasting real: GAS 2/evento 5, três observações de 0% com Brake False,
início [12,176; 12,535] s, fim [13,095; 13,295] s e duração [0,560; 1,119] s;
maior gap interno 280 ms. Isso é candidato observado, não comprovação de técnica.

Posições: 4.650 transições observáveis, 4.636 covered e 14 covered;data_gap;
62 listas nulas unobserved_transition, nenhuma vazia. 4.053 janelas com inside,
**14.572 referências pos**; mediana dos máximos de gap 321 ms, máximo 1.319 ms.
73 eventos têm alguma limitação de janela, incluindo transições desconhecidas.
O status da sessão e das 96 voltas é partial por qualidade/resolução; retorno
CLI 1, arquivos gravados. Nenhuma volta rejeitada.

Conferência final direta com raw: zero divergências nos corpos, limites,
591 cálculos de TimeToFull e nas 4.650 janelas/14.572 referências, incluindo
coords, clocks, roles, gaps e seleção estrita das vizinhas. Cobertura de todas
as condições overlap/coasting e dos 614 cruzamentos full observáveis foi
verificada. Roundtrip Pandas→Arrow preservou valores e listas nativas.
Os 675 eventos de freio foram recalculados **somente em memória** para validar
a compatibilidade do matcher, sem diferenças; seus arquivos não foram regravados.
Os **103 arquivos protegidos**, incluindo raw/manifesto, qualifying e o par
de saídas de freio, conservaram hashes e mtimes.

Skip normal e --all preservaram saídas; force reproduziu o mesmo Parquet.
Alterar minimum_reapplication para 12 pp regenerou 2.346 eventos; restaurar 10 pp
recuperou 2.356 e o mesmo hash. Configuração final é 2/95/10/10/10/1.
Execuções bloquearam rede, importação de FastF1 e acesso a cache. Ruff passou;
nenhuma suíte automatizada ou smoke script foi criada. Casos de Brake
desconhecido, ausência de throttle, relógio fallback e braking desatualizado
foram apenas revisados em código: não ocorreram nesta sessão real.

Etapa 5 permanece pendente: associar eventos à geometria/regiões do circuito,
considerando limites desconhecidos e qualidade das janelas. Nenhuma curva,
ápice, distância de frenagem, feature, clustering, modelo ou dashboard novo.

## Estado preservado: Etapa 4.1, schema e algoritmo versão 2

Refatoração da representação dos eventos em 2026-11-09. Continua um único
`data/processed/events/season=2026/round=13/Q/braking_events.parquet`, com uma
linha por episódio, e o `processing.json` da sessão. Não há arquivos de posição
separados nem pipeline/detector paralelo. A CLI preserva round, force e all.

Arquivos alterados: `braking_events.py` (nomes, schema escalar e gaps),
`position_matching.py` (janelas), `pipeline.py` (Arrow explícito, metadados e
versões), `cli.py` (help da opção legada) e `temporal_validation.py` (somente
comentário sobre a opção legada). Nenhum critério de coleta, seleção, censura
ou validação de relógios foi alterado. README contém o dicionário completo.

As **32 colunas** incluem identidade Season/Round/Session/Driver/DriverNumber/
LapNumber/QualifyingSegment/EventNumber, TimeReference, EventStatus e
EventLimitations, dois índices First/LastObservedBrakeCarRawRowIndex, durações
mínima/máxima, três gaps car, oito limites temporais e seis campos das janelas.

Os limites são `BrakeStart`/`BrakeEnd` + `Earliest`/`Latest` +
`SessionTimeSeconds`/`LapTimeSeconds`. Start: último False / primeiro True;
End: último True / primeiro False. Ambos os referenciais são preservados.
TimeReference identifica o relógio validado usado na detecção/duração/gaps e
seleção das janelas. No fallback existente para Time, limites de SessionTime
inutilizáveis ficam nulos; tempo de volta nunca é rotulado como SessionTime.
Em Monza, todas as voltas usam SessionTime, como anteriormente.

`BrakeStartCarSampleGapMs` e `BrakeEndCarSampleGapMs` medem as transições.
`BrakeEpisodeMaxCarSampleGapMs` mede somente pares consecutivos True → True
dentro do fragmento observado. Exclui gaps de extremidade e aqueles que
separaram fragmentos pelo limite operacional. Se há um único True, fica nulo,
pois não existe par interno para medir; não altera EventLimitations.
As durações continuam EndEarliest − StartLatest / EndLatest − StartEarliest;
ficam nulas nos incompletos. São limites compatíveis, não intervalos estatísticos.

`BrakeStartPositions` e `BrakeEndPositions` têm o mesmo tipo Arrow explícito
`list<struct<Role:string, RawRowIndex:int64, SessionTimeSeconds:double,
LapTimeSeconds:double, X:double, Y:double, Z:double,
DeltaFromPreviousMs:double, Status:string>>`. Não são strings JSON.
Schema explícito também cobre datasets vazios e listas inteiramente nulas.
Pandas lê células como arrays de dicionários; Arrow to_pylist retorna listas.

Cada janela contém a última posição **estritamente antes** de Earliest,
**todas** as posições inside, inclusive coincidências com limites, e a primeira
posição **estritamente depois** de Latest. Mantém ordem e índices raw
zero-based. Nenhuma posição intermediária é descartada ou limitada em quantidade.
DeltaFromPreviousMs é o gap dentro da lista, nulo na primeira entrada. MaxGapMs
da janela é o maior desses gaps, nulo se não houver par. Não há arredondamento
de timestamps, interpolação, resampling, nearest representativo ou Distance.

Campos de auditoria por transição: `BrakeStartPositionWindowStatus` /
`BrakeEndPositionWindowStatus` e respectivos `PositionWindowMaxGapMs`.
Status base `covered` significa ambas as vizinhas estritas; `partial_coverage`
indica vizinha ausente. Sufixo `;data_gap` indica gap > max_gap_seconds;
`;invalid_coordinates` / `;invalid_position_status` registram defeitos de canais.
As amostras são mantidas com esses avisos. Coordenadas inválidas ficam nulas,
preservando índice e demais campos; o raw permanece a referência original.

Transição não observada: lista nula e `unobserved_transition`. Transição
delimitada com stream pos vazio: lista vazia e `no_position_samples`. Relógio
incompatível/timestamps inválidos: lista nula e motivo da validação existente.
Esses casos não excluem o episódio nem mudam seu EventStatus. As quatro colunas
temporais First/LastObservedBrake redundantes foram removidas; os dois índices
permitem recuperar seus valores, inclusive nos episódios incompletos.

Os indicadores antigos de nearest foram substituídos por contagens de status,
janelas nulas/vazias, presença de inside, referências armazenadas, mediana dos
máximos de gaps e maior gap. Percentual de transições com vizinhas inclui as
janelas com data_gap: cobertura não comprova precisão espacial. A janela não
determina o ponto exato onde o piloto acionou/liberou o freio.

`ALGORITHM_VERSION=2` e `SCHEMA_VERSION=2` participam do fingerprint. A versão
do schema também vai nos metadados Arrow. A saída antiga é regenerada sem force.
Hashes de seleção/raw, parâmetros e hash do Parquet continuam protegendo o skip.
Force regrava ambos os arquivos atomicamente, Parquet primeiro e JSON depois.
`--position-warning-ms` foi mantido por compatibilidade, sem efeito nas janelas;
continua registrado e no fingerprint. O help e deprecated_parameters no JSON
explicitam isso. `max_gap_seconds=1.0` permanece ativo e com a mesma regra car.

### Validação manual efetivamente persistida da Etapa 4.1

Monza 2026, round 13, Q: **96 push laps, 675 episódios, 654 completos e 21
incompletos**, preservados. Comparação com a versão anterior: zero diferenças
nas identidades/números de episódios, status, limitações, oito limites temporais
e durações. Os 1.350 índices de primeiro/último True permitiram recuperar os
tempos anteriores; nenhum dado necessário dos incompletos foi perdido.
Há 72 fragmentos com apenas um True, portanto máximo interno car nulo.

Saída: 1.329 janelas observáveis, 1.324 `covered`, 5 `covered;data_gap`;
21 listas nulas `unobserved_transition`, nenhuma vazia. Todas as janelas
observáveis têm vizinhas estritas. Há 1.145 janelas com inside (até três
amostras inside nesta sessão) e **4.145 referências pos**. Mediana dos máximos
de gap das janelas: 340 ms; maior gap: 1.180 ms. Status agregado `partial`,
69 voltas com limitações e 27 sem avisos. A diferença para as antigas 86/10
decorre da substituição dos avisos de nearest pela auditoria das janelas;
EventStatus permanece rigorosamente igual. Código da CLI: 1 por partial.

HAM, volta 14, episódio 1: início [8,493; 8,693] s, fim [11,573; 11,773] s,
duração [2,880; 3,280] s. Gaps Start/End=200/200 ms; máximo interno=480 ms.
Janela Start sem inside:

| Role | Índice raw | Sessão (s) | Volta (s) | XYZ | Gap anterior |
| --- | ---: | ---: | ---: | --- | ---: |
| before | 63 | 4397,616 | 8,454 | (−716; 6967; 1911) | nulo |
| after | 66 | 4397,976 | 8,814 | (−687; 7313; 1913) | 360 ms |

Ambas OnTrack. Z=1911 da primeira posição foi confirmado no raw; o exemplo
do pedido era ilustrativo. Na janela End, before estrito é 11,313 s (índice 87),
inside é 11,573 s (90, coincide com Earliest), after é 11,853 s (92).

Exemplo de várias inside: GAS, volta 2, episódio 6, End [73,056; 73,455] s.
Lista com índices 557/559/560/563, tempos relativos
72,966/73,166/73,386/73,646 s e roles before/inside/inside/after. Gaps
nulo/200/220/260 ms. Coordenadas e SessionTime completos estão no README e Parquet.
NOR volta 3, episódio 5, End: posições 57,037/58,157 s preservadas, com gap
1.120 ms e `covered;data_gap`. HAM volta 8, episódios 1/2: End do primeiro e
Start do segundo são nulos pela mesma lacuna car já registrada na Etapa 4.

Conferência direta com raw: todas as 1.329 seleções de janelas, 4.145 posições,
roles, ordem, vizinhas estritas, inside, gaps e máximos coincidem; zero duplicatas
artificiais ou alterações de coordenadas/tempos. Roundtrip Pandas → Arrow
com schema explícito preservou valores e estruturas. O tipo de lista em tabela
vazia foi inspecionado apenas em memória; não foi persistida uma sessão vazia.

A primeira execução sem force invalidou automaticamente a versão 1.
Repetição e --all preservaram hashes/mtimes das saídas; force regravou ambas e
produziu o mesmo hash do Parquet. A opção legada 200 ms foi aceita, registrada
e provocou regeneração, sem alterar eventos; a configuração final foi
restaurada para 1 s / 150 ms. Rede, importação de FastF1 e acesso ao cache
foram bloqueados durante essas execuções. Os 101 arquivos raw/qualifying,
incluindo manifesto, mantiveram hashes e mtimes. Ruff passou.

Não foram criados testes automatizados nem smoke scripts. Ausência de vizinha,
stream pos vazio e relógios incompatíveis não ocorreram nos dados reais; o
tratamento foi revisado em código. Nenhuma etapa de curvas, ápice, distâncias,
features, clustering ou predição foi implementada.

## Histórico: Etapa 4 validada em 2026-10-14, schema versão 1

O texto desta seção registra a implementação anterior. A representação nearest
e seus indicadores foram substituídos pela Etapa 4.1 descrita acima.

Entrada exclusiva: IsPushLap do qualifying processed vigente. Não há chamada
FastF1, rede ou cache. Saídas em
`data/processed/events/season=2026/round=13/Q/braking_events.parquet` e
`processing.json`, sem cópias completas dos streams. A auditoria inclui
também voltas sem eventos/rejeitadas; identidades incompatíveis ou ambíguas
não geram eventos. O segmento vem do processed atual, não do raw antigo.

Car/pos são separados em memória e mantêm ordem e amostras originais. Índices
`*RawRowIndex` são posições zero-based no Parquet raw, úteis para conferência.
São conferidos campos, tipos, canais, contagens, timestamps ausentes,
duplicados, fora de ordem e gaps. Não há ordenação corretiva nem deduplicação.

Relógio principal: SessionTime, com Time preservado em `*LapTimeSeconds`.
Antes do match são verificadas origens constantes/comuns por
Date − SessionTime e Time − SessionTime; uma evidência completa é necessária,
e qualquer contradição observada impede o match. Fallback para Time exige
origem comprovada por Date − Time. Sem prova de relógio comum, eventos do
carro permanecem utilizáveis temporalmente, mas ficam sem posição associada.
Conversão só no processed por `.dt.total_seconds()`. A margem numérica para
comparação de origens é 1 µs, sem alegação de precisão espacial.

BrakeOn é o intervalo False → True; BrakeOff é True → False. Não há instante
exato estimado. Duração mínima = OffLower − OnUpper; máxima = OffUpper − OnLower.
Ausência de início/fim, canal/tempo desconhecido ou gap produz limites/durações
nulos e EventStatus=incomplete, com EventLimitations. Primeiros/últimos True
observados ainda são salvos. Pulsos curtos são mantidos separados. Os limites
pressupõem ausência de transições adicionais invisíveis entre amostras;
amostragem não prova continuidade física. Brake não mede intensidade.

Parâmetros iniciais: `max_gap_seconds=1.0`, `position_warning_ms=150.0`.
Gap > 1 s rompe a sequência car; no pos impede o match quando atravessa a
cobertura do intervalo. É política operacional configurável, não limite
físico validado. Fragmentos incompletos dos dois lados de um gap podem
corresponder à mesma frenagem física; não somar esses fragmentos como certeza
de frenagens independentes.

A posição associada é a amostra real mais próxima do limite superior da
transição (primeiro True/False), com empate favorecendo a anterior. Delta
assinado no Parquet = posição − carro. Before/After preservam amostras em/antes
do início e em/depois do fim de TODO o intervalo. Sem cobertura ou coordenadas
válidas, posição associada nula e motivo explícito; vizinhas disponíveis
continuam registradas. Não há extrapolação/interpolação. X/Y/Z mantêm unidades
originais. Delta pequeno, inclusive zero, não implica localização exata da
transição. Não usar Distance integrado ou reta entre pontos como distância de
frenagem. Não foram implementadas regiões de curva ou classificação por marcador.

`processing.json` traz hash da seleção, hashes dos arquivos raw consultados,
parâmetros, versão do algoritmo, hash da saída e auditoria por volta.
Skip só ocorre se tudo coincidir. Mudanças de seleção/raw/parâmetros regeneram
automaticamente; force sempre regenera. Parquet e JSON são escritos atomicamente
por arquivo, nessa ordem; divergência de hash após interrupção invalida o skip.
Ao alterar a metodologia, incrementar ALGORITHM_VERSION. Sem lock concorrente:
usar um escritor por sessão/raiz.

### Resultados efetivamente persistidos: Monza 2026

Seleção: 96 push laps, 22 pilotos, hash
`7249d3757245f674cb562aadae372af6066532a4f7ae5f8a28e3d4ee94c2a883`.
Foram lidas 29.783 amostras car e 30.688 pos. Os 675 registros do Parquet
incluem 654 completos e 21 incompletos: 10 on:data_gap, 10 off:data_gap e
1 on:start_of_stream. Nenhuma volta foi rejeitada e todas têm eventos.
Existem 65 gaps car > 1 s em 61 voltas e 50 gaps pos > 1 s em 39 voltas;
máximos 1,360 e 1,319 s. Zero ausências, duplicatas ou retrocessos em Time,
SessionTime e Date nos dois streams. Todos os matches usam SessionTime.

Das 1.329 transições observadas, 1.324 têm posição (99,6238%); cinco ficam
nulas por gap pos. Há 112 matches com aviso > 150 ms. Mediana/máximo do delta
absoluto: 66/246 ms. Percentuais das transições observadas até 50/100/150/250 ms:
39,4281% / 72,4605% / 91,1964% / 99,6238%. O denominador inclui transições
observadas sem posição, mas exclui transições censuradas. Não há quality score.
São 86 voltas partial e 10 success. A CLI retorna 1 para partial/failed,
inclusive quando faz skip; isso não significa que o Parquet deixou de ser salvo.

| Medida | HAM, volta 14, Q3 | LEC, volta 17, Q3 |
| --- | ---: | ---: |
| Amostras car / pos | 309 / 313 | 307 / 311 |
| Episódios completos / incompletos | 7 / 0 | 8 / 0 |
| Mediana do intervalo car | 240 ms | 240 ms |
| Origem de Time em SessionTime | 4389,162 s | 4386,760 s |
| Primeiro BrakeOn relativo | [8,493; 8,693] s | [8,335; 8,735] s |
| Primeiro BrakeOff relativo | [11,573; 11,773] s | [11,495; 11,775] s |
| Incerteza On / Off | 200 / 200 ms | 400 / 280 ms |
| Duração mínima / máxima | 2,880 / 3,280 s | 2,760 / 3,440 s |
| XYZ da posição de início | (−687; 7313; 1913) | (−697; 7185; 1912) |
| Delta pos − primeiro True | +121 ms | 0 ms |
| XYZ da posição de fim | (−303; 8321; 1920) | (−380; 8307; 1920) |
| Delta pos − primeiro False | +80 ms | +21 ms |
| Mediana / máximo do delta absoluto | 80 / 180 ms | 70,5 / 219 ms |
| Cobertura das transições | 14/14 | 16/16 |

Primeiros intervalos de início no relógio principal: HAM
[4397,655; 4397,855] s; LEC [4395,095; 4395,495] s. Date − SessionTime é
constante em ambos os streams: 2026-09-05 13:46:36.604. Os valores relativos
reproduzem as referências fornecidas pelo usuário, sem hardcode.
LEC tem dois pulsos consecutivos com só uma amostra True, em
[37,456; 37,656] → [37,656; 37,855] e
[37,855; 38,135] → [38,135; 38,615] s. Foram preservados separadamente;
suas durações mínimas são zero, devido à resolução, não ausência de frenagem.
HAM volta 8 oferece um exemplo real de censura: o gap entre True a 9,767 e
10,966 s gera fragmentos com off:data_gap e on:data_gap.

### Conferências manuais da Etapa 4

Nos dados reais persistidos, foram conferidas 1.329 transições contra os pares
adjacentes originais, suas incertezas e limites de gap; 3.982 referências de
posição (incluindo vizinhas) contra coordenadas/tempos raw; e os 1.324 matches
contra a posição realmente mais próxima. Zero divergências. Durações completas
coerentes; incompletas nulas. Todas as 96 identidades/segmentos estão na seleção.

Force, repetição sem force, --all e mudança do aviso de 150 para 200 ms foram
executados com importação de FastF1, rede e leitura do cache bloqueadas durante
a conferência. Skip preservou bytes e mtimes dos dois arquivos de saída;
mudança de parâmetro regenerou. Restaurar 150 ms sem force recuperou exatamente
o mesmo hash do Parquet. O estado salvo final usa os parâmetros padrão.

Hashes e mtimes dos 101 arquivos de entrada (100 raw, incluindo manifesto,
sessão, voltas e circuito; mais qualifying processed) permaneceram intactos.
Ruff passou. Não foram criados tests/, pytest, smoke scripts ou testes
automatizados. As verificações de comportamento com dados ausentes, relógios
incompatíveis e duplicatas foram revisão de código; esses defeitos não existem
neste dataset, portanto não foram validados empiricamente nesta sessão.

Próxima etapa, ainda não implementada: relacionar eventos a regiões das curvas
com `circuit.parquet` e a trajetória X/Y, preservando a incerteza temporal.
O marcador não representa automaticamente o início da frenagem ou limites da
curva; escolher o mais próximo não basta como metodologia geral. Não implementar
ápice, perfis, clustering, predição ou dashboard sem nova solicitação.

## Regras importantes a preservar

### Coleta e circuito

A coleta genérica preserva todas as voltas, sem seleção de push laps. A exportação
de telemetria precisa ser solicitada explicitamente. O novo fluxo seletivo usa
as decisões já salvas no processed. Ambos empilham carro e posição com
`DataStream`, sem interpolação; `Distance` é calculado no fluxo de carro.

O circuito é compartilhado pelas sessões do mesmo GP/temporada. `complete`
exige arquivo não vazio e `Distance` numérico, finito e não negativo em todas
as curvas. Não substituir por menos curvas, menos distâncias válidas ou menor
percentual, mesmo com force. Melhorias parciais continuam `incomplete`.

### Processamento de classificação

O processamento lê apenas raw local de Q e não carrega sessões, cache ou
telemetria. Todas as linhas e colunas originais são preservadas. Arquivo
processed existente faz skip; `--force` regenera apenas a saída processada.
`--all` descobre somente rounds com `Q/laps.parquet` local.

`IsBasicValid` considera exclusões de voltas deletadas, imprecisas, com boxes,
tempo ausente/não positivo, piloto ausente, voltas geradas pelo FastF1 e bandeiras.
Dados essenciais desconhecidos também impedem aprovação. `TrackStatus` usa
os códigos conferidos no FastF1 3.8.3: 2 amarela, 4 SC, 5 vermelha, 6/7 VSC;
1 é pista liberada e códigos sem semântica conhecida são excluídos.

`TrackCondition` usa slicks conhecidos (SOFT/MEDIUM/HARD) como indício de DRY;
INTERMEDIATE/WET ou Rainfall verdadeiro indicam WET. Compostos desconhecidos
ficam UNKNOWN sem outra evidência. DRY por composto é uma inferência e sua
origem é registrada; não comprova a condição meteorológica.

`IsValidForAnalysis` exige validade básica, segmento conhecido e DRY.
`IsPushLap` acrescenta `LapTime <= melhor candidata do piloto/segmento × 1.02`.
O threshold é configurável; 102% é um parâmetro inicial de pesquisa.
Uma volta válida pode não ser push. O ratio é calculado somente nas candidatas.
Os motivos de invalidade são acumulados em `ExclusionReason`.

## Limites de Q1/Q2/Q3 implementados

A coleta de `Q` grava `qualifying_segments` no `session.json`, como lista de
objetos `segment`/`start`/`end`. As durações textuais usam o mesmo relógio de
`LapStartTime` e `PitOutTime`, com intervalos `[start, end)`. O processador
permanece local e usa `PitOutTime` para atribuir out laps.

A fonte preferida é `timing_split_times`: `_timing_starts()` é o único ponto de
acesso a `session._session_split_times`. A implementação local do FastF1 3.8.3
foi inspecionada: o parser usa o contador de `BestLapTimes`, produz cortes
aproximados de Q2/Q3 e define o início de Q1 como zero. Esses cortes particionam
voltas; não são necessariamente os instantes de pista liberada. A sentinela
interna de um dia representa segmento ausente, nunca uma duração a exportar.

Sem timing utilizável, o fallback `session_status` segue Started/Aborted/Finished:
Started após Aborted continua o mesmo segmento; Finished limpa a suspensão e
permite que um Started posterior abra o seguinte. A suspensão fica dentro de um
único intervalo. Transições ambíguas são recusadas no fallback. Timing que omita
segmentos identificáveis por status também cede ao fallback.

Cada intervalo acaba no início do seguinte; o último usa o último timestamp de
status, como no FastF1, exigindo um estado final Finished/Finalised/Ends/Aborted.
Podem existir só um ou dois segmentos. Fonte ou encerramento indisponíveis geram
lista vazia e `qualifying_segments_source: unavailable`, com aviso. Um histórico
que omita completamente um segmento pode continuar ambíguo; a integridade dos
dados de origem limita o fallback. Não estimar por durações regulamentares,
ordem das voltas ou gaps. Não editar raw manualmente para fabricar limites.

O JSON guarda também `qualifying_segments_source`, uma lista mínima de
`session_status` (`time`/`status`), `qualifying_segments_collected_at` e
`qualifying_segments_fastf1_version`. O enriquecimento sem force preserva os
demais campos e sua proveniência original. A pipeline detecta limites ausentes,
vazios ou inválidos e fonte ausente, permitindo nova carga normal sem telemetria.
Com intervalos válidos e fonte registrada, volta ao skip sem carregar FastF1.
Não exige três segmentos para skip. Intervalos já aceitos requerem `--force`
para revisão após correção na fonte; extração indisponível não apaga limites
válidos anteriores, mesmo com force. Outras modalidades de sessão não mudaram.

## Validação manual: Monza 2024

GP: Monza 2024, round 16, classificação. Resultado efetivamente salvo em
`data/processed/laps/season=2024/round=16/Q/qualifying_laps.parquet`:

| Medida | Resultado |
| --- | ---: |
| Voltas / colunas originais preservadas | 276 / 31 |
| Voltas com validade básica | 80 |
| Válidas para análise / push laps | 80 / 75 |
| Q1 / Q2 / Q3 conhecidos | 123 / 94 / 59 |
| Segmentos desconhecidos | 0 |
| DRY por composto SOFT | 276 |

Em 2026-09-09, a coleta usou o cache oficial em modo offline e não carregou
telemetria. Foram persistidos no JSON, com fonte `timing_split_times`:

| Segmento | start | end |
| --- | --- | --- |
| Q1 | `0 days 00:00:00` | `0 days 00:38:01.643000` |
| Q2 | `0 days 00:38:01.643000` | `0 days 01:01:02.199000` |
| Q3 | `0 days 01:01:02.199000` | `0 days 01:18:38.355000` |

As 11 transições de status também foram salvas. O último corte é o timestamp
de Finalised/Ends. A coleta sem force modificou apenas esse JSON e o manifesto
entre os 79 arquivos raw encontrados. A segunda coleta fez skip sem carregar a
sessão e alterou somente o registro da tentativa no manifesto. Os demais raw,
inclusive Monza 2026, conservaram hashes/timestamps.

`process_qualifying.py --season 2024 --round 16 --force` foi executado com conexões
de rede bloqueadas, retornou 0 e salvou o resultado acima. As 31 colunas raw
conservaram valores e tipos, e nenhum arquivo/manifesto raw mudou no processamento.
Ruff passou; não foram criados testes automatizados.

A comparação por piloto/número de volta coincide com
`session.laps.split_qualifying_sessions()` nas 276 voltas. A conferência antiga
com intervalos Started/Finished, somente em memória, tinha 119/89/53 e 15
desconhecidas. Foi reproduzida para investigar a diferença: as 15 são in laps
iniciadas após Finished (4/5/6 por segmento), e todas continuam inválidas. As
80 candidatas e a identidade das 75 push laps são as mesmas. HAM/RUS/LEC/VER têm
5/5/7/5 push laps; os 45 grupos piloto/segmento têm melhor ratio 1.0, e 5
candidatas não são push. **Os 75 push agora estão efetivamente no Parquet salvo.**

Out laps de HAM/RUS/LEC/VER foram inspecionadas nas duas transições. HAM volta 7:
LapStartTime=00:31:22.787, PitOutTime=00:44:06.291, Q2. HAM volta 13:
LapStartTime=00:57:51.096, PitOutTime=01:04:39.678, Q3. A ancoragem por PitOutTime
foi preservada. Uma nova carga sem telemetria perde LapStartDate no objeto
FastF1 em memória, mas os demais valores coincidem; o Parquet raw com essa
coluna preenchida foi preservado pelo skip, sem regressão.

O fallback foi conferido apenas em memória, ocultando os splits no objeto da
sessão e usando os status reais: 123/94/59, 80 candidatas e 75 push, compatíveis
com o FastF1 em fallback. Monza não tem red flags; a lógica de reinícios foi
revisada contra o código da versão 3.8.3, mas não validada empiricamente numa
sessão interrompida nesta tarefa.

## Execução manual: Monza 2026, round 13, Q

Em 2026-09-09, a pedido do usuário, foram executados os comandos:

```powershell
.venv\Scripts\python.exe scripts/collect_data.py --season 2026 --round 13 --session Q --telemetry --drivers BOR HUL
.venv\Scripts\python.exe scripts/process_qualifying.py --season 2026 --round 13 --force
```

Ambos retornaram 0. A coleta reutilizou os dados FastF1 disponíveis no cache,
enriqueceu o JSON de 2026 com fonte `timing_split_times`, preservou os Parquets
existentes de voltas/circuito pelo skip e gravou 24 arquivos novos de telemetria:
BOR e HUL, voltas 1 a 12 de cada piloto, sem falhas. A exportação inclui todas
essas voltas; aquela execução precedeu a implementação da coleta seletiva.

Limites efetivamente persistidos em
`data/raw/sessions/season=2026/round=13/Q/session.json`:

| Segmento | start | end |
| --- | --- | --- |
| Q1 | `0 days 00:00:00` | `0 days 00:37:23.459000` |
| Q2 | `0 days 00:37:23.459000` | `0 days 00:59:23.328000` |
| Q3 | `0 days 00:59:23.328000` | `0 days 01:17:26.091000` |

O JSON contém 11 transições de status, sem Aborted. O processamento local
salvou `data/processed/laps/season=2026/round=13/Q/qualifying_laps.parquet` com
307 voltas: Q1=147, Q2=100, Q3=60, desconhecidas=0, validade básica=103,
válidas para análise=103 e push=96. As 31 colunas originais conservaram valores
e tipos. As 307 voltas ficaram DRY por composto, sem confirmação meteorológica;
o threshold continua 1.02.

| Piloto | Arquivos de telemetria | Amostras car / pos | Voltas Q1 / Q2 / Q3 | Válidas / push |
| --- | ---: | ---: | --- | --- |
| BOR | 12 | 9280 / 9468 | 6 / 6 / 0 | 4 / 4 |
| HUL | 12 | 9292 / 9482 | 6 / 6 / 0 | 4 / 4 |

Para ambos, as push laps são 2 e 5 em Q1, 8 e 11 em Q2. Foram lidos os 24
Parquets para conferir que todos contêm os fluxos car/pos e identidades coerentes
de temporada, round, sessão, piloto e volta. Esses são resultados dos arquivos
salvos, disponíveis para a validação manual do usuário. Nenhum módulo de código
ou teste automatizado foi criado ou alterado nesta execução.

## Coleta seletiva de telemetria implementada

`scripts/collect_push_telemetry.py --season YYYY --round RR` lê exclusivamente
`processed/laps/season=YYYY/round=RR/Q/qualifying_laps.parquet` e solicita somente
IsPushLap=True. Não recebe `--drivers`, não recalcula nenhuma decisão científica
e não escreve processed, session.json, raw laps ou circuito. Usa a configuração
de caminhos existente, com `--project-root` e F1_ANALYSIS_ROOT.

Antes de carregar FastF1, valida o esquema e cada push lap: IsPushLap booleano
sem nulos; LapNumber inteiro positivo (12.0 é aceito); QualifyingSegment em
Q1/Q2/Q3; DriverNumber ou Driver; flags IsValidForAnalysis, IsBasicValid e
IsAccurate verdadeiras, quando presentes. Ausência das flags redundantes gera
aviso; violação, identidade inconsistente ou duplicata rejeita a volta, sem
corrigir o processed. Duplicatas True/False da mesma identidade também são
recusadas. Season/Round/Session, quando presentes no processed, são conferidos.

O match prefere DriverNumber + LapNumber. Driver é complemento e fallback só
quando não há número no processed. Zero/múltiplos matches geram
missing_selected_lap/ambiguous_selected_lap, sem escolher arbitrariamente.
Identificadores complementares podem ser resolvidos pelo FastF1 para proveniência;
duplicatas reveladas por aliases após a carga são recusadas antes da extração.

Reutiliza raw_lap_telemetry(), get_car_data/get_pos_data com pad=0 e
interpolate_edges=False, Distance no car, concat sem merge/interpolação e escrita
atômica. Os tipos temporais não mudam. FastF1 pode carregar os streams da sessão
inteira internamente; apenas a persistência é seletiva. Nenhuma segunda árvore
de telemetria foi criada.

Novos arquivos acrescentam DriverNumber, QualifyingSegment e PushLapThreshold
às identidades Season/Round/Session/Driver/LapNumber. Arquivos genéricos antigos
são reutilizáveis, com a proveniência da seleção atual registrada por volta no
manifesto. A existência de arquivo não determina a seleção científica. Segmento
ou threshold antigos em telemetria descrevem sua coleta original.

Sem force, cada arquivo existente faz skip, após inspeção da identidade e dos
streams. Complete exige car e pos; partial indica um só; failed registra rejeição,
dados inválidos, nenhum stream ou falha da operação. A classificação não certifica
qualidade de todos os canais. Parcial existente também faz skip, com aviso de
--force. Force regrava apenas a seleção vigente. Nenhum antigo fora da seleção é
apagado. Ausência de ambos os streams não produz Parquet vazio; falha de escrita
preserva a versão anterior.

Sem push laps ou sem arquivos pendentes, não há carga FastF1. --all descobre
apenas rounds com processed de Q local e continua após falhas individuais.
Ausência/falha de processed ou carga é registrada; o coletor não baixa/processa
GPs para criar sua própria entrada. Erro no manifesto interrompe o lote.

Retorno e manifesto registram selected_laps/selected_drivers, already_available
(completas reutilizadas), skipped (todos os arquivos reutilizados), collected
(arquivos escritos, inclusive parciais), available (completas verificadas),
partial, failed, missing_selected_laps e ambiguous_selected_laps. Ações e
disponibilidade são contadores sobrepostos. selection_path/selection_sha256 e
selection_threshold identificam a entrada consumida. O manifesto guarda registros
por volta no histórico de attempts com operation=push_telemetry e um resumo
compacto na entrada da sessão. Esse resumo é uma fotografia datada, não fonte
da seleção. Um processo de coleta por raiz continua sendo obrigatório.

## Última validação manual: coleta seletiva de Monza 2024

Executada em 2026-09-09 com FastF1 3.8.3 e cache offline. O processed tinha 276
voltas, 80 válidas e 75 push laps de 20 pilotos, threshold 1.02, sem violações.
Hash consumido: `ebc371c6986afd7df97fc02f66a008101787d7e01c70e03191bf07941d4fd60b`.

| Execução | Selecionadas | Já completas reutilizadas | Gravadas | Completas | Partial / failed / missing / ambiguous |
| --- | ---: | ---: | ---: | ---: | --- |
| Primeira sem force | 75 | 10 | 65 | 75 | 0 / 0 / 0 / 0 |
| Repetição sem force | 75 | 75 | 0 | 75 | 0 / 0 / 0 / 0 |
| Force | 75 | 0 | 75 | 75 | 0 / 0 / 0 / 0 |
| --all 2024 | 75 | 75 | 0 | 75 | 0 / 0 / 0 / 0 |

Push laps por piloto: ALB=6, ALO=3, BOT=1, COL=1, GAS=4, HAM=5, HUL=5,
LEC=7, MAG=3, NOR=4, OCO=4, PER=5, PIA=5, RIC=3, RUS=5, SAI=5, STR=1,
TSU=1, VER=5, ZHO=2. A inspeção manual conferiu as voltas de HAM/RUS/VER
(Q1: 2; Q2: 8,11; Q3: 14,17) e LEC (Q1: 2,5; Q2: 8,11,14; Q3: 17,20).

Havia 36 arquivos de telemetria: 10 selecionados e 26 não selecionados. Foram
criados exatamente 65 arquivos ausentes da seleção, sem novas voltas não push.
Os 26 antigos fora da seleção mantiveram hashes/timestamps em todas as execuções,
inclusive force. Agora há 101 arquivos em raw/telemetry/.../2024/16/Q: 75
selecionados e os 26 antigos preservados. O manifesto distingue essa população.

Os 75 Parquets foram lidos para conferir streams, identidade e tipos de Time,
SessionTime e Date; Distance permaneceu nula em pos. A repetição fez skip com a
função de carregamento FastF1 bloqueada durante a conferência. Force alterou
exatamente as 75 telemetrias selecionadas e o manifesto, sem criar/remover
arquivos. --all encontrou somente round 16 no processed de 2024.

Todos os processed, raw laps, circuitos e session.json mantiveram hashes e
timestamps. Os dados de 2026 não foram alterados nesta coleta seletiva. Os
resultados acima foram efetivamente persistidos e auditados no manifesto;
não são apenas uma simulação em memória. Após force, as oito colunas de
identidade/proveniência foram conferidas nos 75 Parquets, sem inconsistências.
Ruff check e format --check passaram nos 24 arquivos Python. Nenhum teste
automatizado foi criado.

## Comandos úteis e retomada

```powershell
python scripts/collect_data.py --season 2024 --round 16 --session Q
python scripts/process_qualifying.py --season 2024 --round 16
python scripts/process_qualifying.py --season 2024 --round 16 --force
python scripts/process_qualifying.py --season 2024 --all
python scripts/collect_push_telemetry.py --season 2024 --round 16
python scripts/collect_push_telemetry.py --season 2024 --round 16 --force
python scripts/collect_push_telemetry.py --season 2024 --all
python scripts/process_telemetry_events.py --season 2026 --round 13
python scripts/process_telemetry_events.py --season 2026 --round 13 --force
python scripts/process_telemetry_events.py --season 2026 --all
python scripts/process_throttle_events.py --season 2026 --round 13
python scripts/process_throttle_events.py --season 2026 --round 13 --force
python scripts/process_throttle_events.py --season 2026 --all
python -m ruff check src scripts
python -m ruff format --check src scripts
```

Sem ativar a venv no Windows, use `.venv\Scripts\python.exe` no lugar de `python`.

Para retomar em outra conversa: "Leia AGENTS.md, CONTEXTO_PROJETO.md e README.md
para recuperar o contexto. Depois, trabalhe na seguinte tarefa: ...".

Os dados históricos de Monza 2024 foram removidos na limpeza de 2026-10-14.
Monza 2026 dispõe dos eventos de freio da Etapa 4.1 e dos eventos de acelerador
da Etapa 4.2, com posições originais observadas e auditorias próprias.
Segmentação de curvas, comparação de pilotos, features e ML permanecem
pendentes. Reamostragem global a cada 5 metros foi explicitamente excluída
da proposta atual. A lista não autoriza iniciar novas etapas sem solicitação.

## Histórico da aplicação

Neste computador foram encontrados arquivos de sessão JSONL na pasta de sessões
do Codex, no perfil do usuário. Eles são registros locais da aplicação;
este documento conserva um resumo portátil do projeto. Não foi feita uma
exportação integral da conversa ou um backup externo nesta tarefa.

O Codex CLI permite retomar conversas salvas com `codex resume`, se instalado.
O arquivo `AGENTS.md` é o mecanismo documentado para instruções do projeto.
Referências oficiais: [retomar conversas](https://learn.chatgpt.com/docs/codex/cli)
e [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
