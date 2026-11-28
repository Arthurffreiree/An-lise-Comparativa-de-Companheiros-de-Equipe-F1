# F1 Analysis — infraestrutura de dados do TCC

Projeto de análise de telemetria da Fórmula 1 cujo objetivo científico principal
é **identificar, caracterizar e comparar estilos de pilotagem na Fórmula 1**,
principalmente em diferentes tipos de curva. A previsão
de desempenho entre companheiros será uma aplicação secundária, com avaliação
de incerteza. Esta versão implementa coleta, armazenamento, cache, preparação
local das voltas de classificação, coleta seletiva de telemetria e **validação
temporal e detecção de eventos de frenagem e acelerador nas amostras originais**.
A Etapa 7A categoriza os complexos por velocidade com K-Means, e a 7B compara a
pilotagem dos companheiros de equipe nos mesmos complexos, com comparação pareada
e um classificador supervisionado.
A Etapa 5.1 acrescenta âncoras observadas dos marcadores de curvas nas push laps,
com correspondência ordenada, auditoria e notebook próprio de validação.
A Etapa 5.2 acrescenta mínimos locais de Speed, proeminência e contexto de eventos,
com diagnóstico espacial no notebook, sem definir regiões de curva.
A Etapa 5.3A identifica complexos operacionais por consenso entre pilotos,
preserva passagens sem intervenção e mantém fronteiras inconclusivas explícitas.
A Etapa 5.3B gera uma passagem por volta em cada região, com janelas observáveis,
e a 5.4 associa a essas passagens os eventos de freio e acelerador e os mínimos de
velocidade, com ambiguidades explícitas e qualidade separada da associação. A
Etapa 6 extrai oito features por passagem, nas unidades originais, com brackets de
incerteza e ausências explícitas, sem normalização nem clustering.

Para retomar o desenvolvimento em outra conversa do Codex, consulte
[CONTEXTO_PROJETO.md](CONTEXTO_PROJETO.md), com decisões, histórico resumido e
pendências. [AGENTS.md](AGENTS.md) orienta futuras sessões a ler esse contexto.

**Estado local em 2026-10-14:** houve uma limpeza dos dados a pedido do usuário.
Depois dela, foram encontrados novos dados locais de Monza 2026, round 13, Q,
com 96 push laps e suas telemetrias. A Etapa 4 processou esses arquivos e salvou
675 episódios de frenagem. As validações anteriores à limpeza, inclusive Monza
2024, são históricas; seus arquivos não foram restaurados por esta etapa.
Em 2026-11-09, a Etapa 4.1 regenerou esses mesmos episódios no schema versão 2,
com 32 colunas e janelas de posições aninhadas; raw e seleção foram preservados.
Na mesma data, a Etapa 4.2 acrescentou 2.356 eventos de acelerador/condições dos
pedais em um novo Parquet com 58 colunas. Os 675 braking events e sua proveniência
continuam intactos. Os resultados atuais e suas limitações estão descritos abaixo.

## Instalação

Use **Python 3.12**. O projeto utiliza FastF1 `>=3.9.2,<3.10`, com suporte à
autenticação exigida pela fonte de telemetria. A versão instalada é 3.9.2;
as coletas históricas documentadas com 3.8.3 preservam sua proveniência.

Na raiz do projeto, no Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
```

No Prompt de Comando, a ativação é `.venv\Scripts\activate.bat`. Sem ativação,
também funciona `.venv\Scripts\python.exe -m pip install -e .`.

Linux/macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

O layout `src/` requer a instalação do pacote; não é necessário configurar PYTHONPATH.
Opcionalmente, instale o Ruff para verificar imports e formatação com
`python -m pip install -e ".[dev]"`. A Etapa 7 (aprendizado de máquina) usa o
scikit-learn, instalado com `python -m pip install -e ".[ml]"`.

Dependências diretas:

| Pacote | Finalidade |
| --- | --- |
| FastF1 `>=3.9.2,<3.10` | Sessões, calendário, voltas, telemetria, circuito, cache e autenticação |
| pandas `>=2.2,<3` | DataFrames e tipos temporais |
| pyarrow `>=18,<24` | Leitura e escrita de Parquet |
| Ruff, extra `dev` | Verificação de imports, estilo e formatação |
| Matplotlib e ipykernel, extra `notebooks` | Gráficos e execução dos notebooks de inspeção |
| scikit-learn `>=1.5,<2`, extra `ml` | K-Means da Etapa 7A e classificador da 7B; traz o joblib (modelo da 7A e permutações paralelas da 7B) |

As faixas aceitas estão no `pyproject.toml`. Os metadados de cada sessão registram a
versão do FastF1 usada na coleta.

**Ambiente exato.** `requirements-lock.txt` registra as versões exatas dos 72 pacotes
do ambiente em que a pipeline foi reproduzida byte a byte (2026-11-16):
- CPython 3.12.10 (64 bits), Windows 11, pip 25.0.1;
- inclui os extras `dev`, `notebooks` e `ml`, mas não o próprio `f1-analysis`;
- é a saída de `pip freeze --exclude-editable`, gerada em 2026-11-28;
- a última instalação nesse ambiente foi em 2026-11-13.

Para recriar o ambiente:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.venv\Scripts\python.exe -m pip install -e . --no-deps
```

Conferência feita em 2026-11-28, num ambiente novo fora do projeto:
- a instalação pelo lock levou cerca de 2 minutos;
- o `pip freeze` do ambiente novo bateu com o arquivo nos 72 pacotes, sem diferenças;
- `pip check` não acusou conflitos;
- as versões satisfazem as faixas do `pyproject.toml`, inclusive as dos extras.

A pipeline não foi reexecutada nesse ambiente novo. A reprodução byte a byte foi feita
no `.venv` do projeto, que tem essas mesmas versões.

Se o ambiente mudar, regenere o arquivo com `pip freeze --exclude-editable` e atualize o
cabeçalho. Foi gerado no Windows; em outro sistema, as versões fixadas podem não ter
pacote compilado disponível.

## Autenticação F1 TV

As coletas carregam `F1_USERNAME` e `F1_PASSWORD` do ambiente ou de `.env.local`
na raiz do projeto. Para configurar outro ambiente, copie `.env.example` para
`.env.local` e preencha os valores somente no arquivo local. Variáveis já
definidas no processo têm precedência. `.env.local` é ignorado pelo Git;
o exemplo versionado contém apenas placeholders.

O arquivo aceita `KEY=value` ou valores entre aspas simples/duplas, sem expansão
de variáveis ou escapes. Comentários ocupam linhas próprias; `#` e `=` dentro
do valor são preservados. Somente as duas variáveis oficiais são carregadas.

```powershell
.venv\Scripts\python.exe scripts/authenticate_f1.py
```

A função `authenticate()` em `collection/authentication.py` verifica ou obtém um
token válido; o comando confirma com `Sign-in successful.`. `--force` solicita
renovação e `--project-root` permite outra raiz. O FastF1 mantém o token na pasta
do usuário e o reutiliza enquanto válido. Durante a coleta, o próprio FastF1
autentica/renova quando precisa acessar a fonte: importar o módulo ou consultar
dados disponíveis no cache não força login. As credenciais não são argumentos
de linha de comando, nem são copiadas para dados, manifesto ou notebooks.

O comando nativo `python -m fastf1 auth f1tv --status` consulta o token armazenado;
o carregamento de `.env.local` pertence aos scripts deste projeto. Processamento
e notebooks consomem os arquivos locais e não precisam autenticar.

Se a coleta registrar apenas `Failed to load session info data!` (e os demais
`Failed to load ...`) com token válido, confira VPN ou proxy. O servidor de live
timing da F1 pode bloquear o IP de saída com `403 Request blocked` do CloudFront
antes da autenticação; o FastF1 não mostra esse código. Em 2026-11-12 isso ocorreu
com VPN ligada, e a coleta funcionou ao desligá-la. As tentativas falhas ficam no
manifesto como `partial`/`failed`, sem arquivos de sessão.

## Execução

Os exemplos abaixo são comandos de uma linha válidos na raiz do projeto.

```bash
python scripts/collect_data.py --season 2025 --round 16 --session Q
python scripts/collect_data.py --season 2025 --event Monza --session Q
python scripts/collect_data.py --season 2025 --round 16 --session Q --telemetry --drivers HAM LEC
python scripts/collect_data.py --season 2025 --round 16 --session Q --telemetry --drivers HAM LEC --force
python scripts/collect_data.py --season 2025 --all --session Q
python scripts/collect_data.py --help
```

Também é possível usar `f1-collect` ou `python -m f1_analysis.cli` com os mesmos
argumentos. `--round`, `--event` e `--all` são mutuamente exclusivos. Sessões aceitas:
`FP1`, `FP2`, `FP3`, `Q`, `Sprint`/`S`, `Race`/`R`, `SQ` e `SS`, quando existirem no
calendário. Nomes completos, como `Qualifying`, são convertidos ao código canônico.

Sem `--telemetry`, os fluxos de carro/posição não são carregados e nenhum Parquet
individual de telemetria é salvo. `--all` apenas percorre os GPs retornados pelo
calendário FastF1, excluindo testes de pré-temporada. Ele não habilita telemetria.

Com `--telemetry --drivers HAM LEC`, são persistidas apenas as voltas desses
pilotos. Números também são aceitos, por exemplo `--drivers 44 16`. **Usar
`--telemetry` sem `--drivers` solicita explicitamente todos os pilotos.** Na coleta
genérica não há filtros de pista seca, validade, `IsAccurate`, push laps ou melhor
volta. Para o pipeline científico, use o fluxo de coleta seletiva descrito abaixo.

O FastF1 baixa os fluxos de telemetria da sessão inteira quando `telemetry=True`;
o filtro de pilotos limita os arquivos do dataset, não os downloads da API.

As falhas de um GP, coletor ou volta são registradas e as demais operações
prosseguem. O resumo final distingue `success`, `skipped`, `partial` e `failed`.
Código de saída: `0` para sucesso/skip, `1` para falhas de coleta/infraestrutura e
`2` para argumentos inválidos. Um calendário indisponível também aparece no manifesto.

## Estrutura

```text
.
├── data/                           # criado automaticamente, ignorado pelo Git
│   ├── cache/fastf1/
│   ├── raw/
│   │   ├── sessions/
│   │   ├── laps/
│   │   ├── telemetry/
│   │   ├── circuits/
│   │   └── manifest.json
│   ├── processed/laps/             # voltas de Q com flags e motivos
│   ├── processed/events/           # freio e acelerador, com metadados próprios
│   ├── processed/corner_mapping/   # âncoras dos marcadores e auditoria espacial
│   ├── processed/speed_minima/     # mínimos observados, proeminência e contexto
│   ├── processed/corner_complexes/ # estados, evidências, votos e grupos da 5.3A
│   ├── processed/complex_regions/  # passagens por volta e janelas da 5.3B
│   ├── processed/complex_associations/  # eventos e mínimos por passagem (5.4)
│   ├── processed/driving_features/ # features de pilotagem por passagem (6)
│   ├── processed/corner_categories/ # categorias de velocidade e modelo K-Means (7A)
│   ├── processed/teammate_comparison/ # comparação entre companheiros (7B)
│   └── features/                   # reservado para etapas futuras
├── logs/                           # criado automaticamente, ignorado pelo Git
├── notebooks/
│   ├── full_pipeline_walkthrough.ipynb  # pipeline inteira passo a passo, com glossário
│   ├── pipeline_walkthrough_summary.ipynb  # versão resumida, com exemplos de dados
│   ├── step_5_3a_corner_complexes.ipynb  # comparação entre circuitos
│   ├── step_5_3a_generalization_austin_suzuka.ipynb  # generalização e mapas
│   ├── step_5_3b_complex_regions.ipynb  # passagens e janelas por volta
│   ├── step_5_4_complex_associations.ipynb  # eventos e mínimos por passagem
│   ├── step_6_driving_features.ipynb  # features, cobertura e companheiros
│   ├── step_7a_kmeans_corner_categories.ipynb  # modelo da 7A (17 circuitos, k=5)
│   ├── step_7a_k5_vs_k3.ipynb      # por que k=5 e não k=3
│   ├── step_7b_teammate_comparison.ipynb  # companheiros: diferenças e classificador
│   ├── season_2026/
│   │   ├── season_2026_pipeline_coverage.ipynb  # status, qualidade e cobertura por round
│   │   └── season_2026_step_7a_kmeans_all_circuits.ipynb  # teste do K-Means com 17 circuitos
│   ├── australia_2026/
│   │   ├── australia_2026_collection_selection.ipynb
│   │   ├── australia_2026_step_4_events.ipynb
│   │   ├── australia_2026_step_5_1_corner_mapping.ipynb
│   │   └── australia_2026_step_5_2_speed_minima.ipynb
│   ├── brasil_2026/
│   │   └── norris_brasil_2026_velocidade_curvas.ipynb
│   └── monza_2026/
│       ├── lec_volta17_velocidade_curvas.ipynb
│       ├── step_5_1_corner_mapping.ipynb
│       └── step_5_2_speed_minima.ipynb
├── src/f1_analysis/
│   ├── cli.py
│   ├── collection/
│   │   ├── authentication.py
│   │   ├── session_collector.py
│   │   ├── qualifying_segments.py
│   │   ├── lap_collector.py
│   │   ├── telemetry_collector.py
│   │   ├── push_telemetry_collector.py
│   │   ├── push_telemetry_cli.py
│   │   ├── circuit_collector.py
│   │   ├── pipeline.py
│   │   └── manifest.py
│   ├── processing/
│   │   ├── __init__.py
│   │   ├── qualifying_laps.py
│   │   ├── cli.py
│   │   ├── corner_mapping/         # marker_matching.py, pipeline.py e cli.py
│   │   ├── speed_minima/           # detecção, contexto, pipeline e CLI
│   │   ├── corner_complexes/       # episódios, pleno, associação e consenso
│   │   ├── complex_regions/        # janelas de referência, local e operacional
│   │   ├── complex_associations/   # junção evento → episódio → passagem e mínimos
│   │   ├── driving_features/       # oito features por passagem, com status e brackets
│   │   └── telemetry/
│   │       ├── temporal_validation.py
│   │       ├── braking_events.py
│   │       ├── position_matching.py
│   │       ├── pipeline.py
│   │       ├── cli.py
│   │       ├── throttle_events.py
│   │       ├── throttle_pipeline.py
│   │       └── throttle_cli.py
│   ├── ml/corner_categories/       # dataset, K-Means 1D, pipeline e CLI da 7A
│   ├── ml/teammate_comparison/     # pares, diferenças, classificador e CLI da 7B
│   ├── config/settings.py
│   └── utils/
│       ├── paths.py
│       ├── storage.py
│       └── logging.py
├── scripts/
│   ├── authenticate_f1.py
│   ├── collect_data.py
│   ├── process_qualifying.py
│   ├── collect_push_telemetry.py
│   ├── process_telemetry_events.py
│   ├── process_throttle_events.py
│   ├── map_corner_anchors.py
│   ├── process_speed_minima.py
│   ├── process_corner_complexes.py
│   ├── process_complex_regions.py
│   ├── process_complex_associations.py
│   ├── process_driving_features.py
│   ├── train_corner_categories.py
│   └── compare_teammates.py
├── .gitignore
├── .python-version
├── README.md
├── pyproject.toml
└── requirements-lock.txt     # versões exatas do ambiente das execuções verificadas
```

As pastas de dados são materializadas na primeira coleta. O processamento grava
seus arquivos em `processed/`; `features/` permanece reservada para uma etapa
futura. Não precisam de `.gitkeep`.

`config/settings.py` centraliza `PROJECT_ROOT`, `DATA_DIR`, `RAW_DATA_DIR`,
`PROCESSED_DATA_DIR`, `FEATURES_DATA_DIR`, `FASTF1_CACHE_DIR` e `LOG_DIR` usando
`pathlib.Path`. No checkout, o padrão é a raiz do projeto, independentemente do
diretório de execução. Para escolher outra raiz, use:

```bash
python scripts/collect_data.py --season 2024 --event Monza --project-root ./outra-coleta
```

Também existe a variável de ambiente `F1_ANALYSIS_ROOT`. Precedência:
`--project-root` > variável de ambiente > checkout > diretório atual, caso o
pacote esteja instalado fora do checkout. Importar a configuração não cria pastas.

## Cache e dataset persistente

**`data/cache/fastf1/`** é o cache oficial, habilitado por
`fastf1.Cache.configure(cache_dir=...)` antes de acessar sessões ou calendário. Contém
respostas e objetos processados internamente pelo FastF1 para reutilização.

**`data/raw/`** é o dataset persistente e auditável do TCC. Os dados são os
fornecidos pelo FastF1, que já aplica seu próprio parsing e correções; não são
cópias byte a byte das respostas HTTP.

Exemplo para a classificação de Monza 2024, round 16:

```text
data/raw/sessions/season=2024/round=16/Q/session.json
data/raw/laps/season=2024/round=16/Q/laps.parquet
data/raw/telemetry/season=2024/round=16/Q/HAM/lap=12.parquet
data/raw/telemetry/season=2024/round=16/Q/RUS/lap=14.parquet
data/raw/circuits/season=2024/round=16/circuit.parquet
data/raw/manifest.json
```

Com `force=False`, os coletores reutilizam arquivos existentes; o circuito pode
ser completado automaticamente conforme a regra de `Distance` descrita abaixo.
Antes de carregar uma sessão, o pipeline verifica os artefatos básicos, os
limites de classificação para `Q` e, quando solicitada,
a existência de arquivos de todas as voltas dos pilotos escolhidos. Uma coleta
completa é ignorada sem chamar `get_session`/`Session.load`. Nomes previamente
resolvidos, local e nome oficial são lembrados no manifesto; uma grafia nova ou
um local associado a dois GPs precisa de resolução pelo FastF1. `--all` ainda
consulta o calendário com cache.

`--force` regenera os artefatos solicitados **mantendo o cache FastF1 ativo**.
Não significa forçar novos downloads nem remover arquivos de outros pilotos.
Artefatos ausentes são tentados novamente. Sem `--force`, são permitidos o
complemento de `Distance` do circuito e o enriquecimento do `session.json` de Q
com limites ausentes ou inválidos, conforme as regras de cada artefato.

JSON e Parquet são escritos em arquivo temporário no mesmo diretório e depois
substituídos atomicamente. Uma falha de escrita preserva a versão anterior. Não
há transação entre todos os artefatos; uma interrupção pode deixar a sessão
parcialmente coletada, e a próxima execução completa o que falta.

## Conteúdo e proveniência

Metadados incluem temporada, round, nome e nome oficial do evento, circuito,
país, local, sessão, data programada fornecida pelo FastF1, horário UTC de coleta
e versão da biblioteca. Campos indisponíveis são `null`; o nome de circuito vem
de `session_info.Meeting.Circuit.ShortName`, sem inferi-lo pelo local.

As voltas preservam **todas as colunas de `session.laps`**, inclusive colunas
extras, tempos, pneus, flags, voltas deletadas e passagens pelos boxes. Não se
salva o índice técnico do DataFrame; `DriverNumber` e `LapNumber` permanecem.
Parquet conserva timestamps, durações e valores nulos. Falhas de serialização
são explícitas; colunas incompatíveis não são descartadas silenciosamente.

Para ler dados locais:

```python
import pandas as pd

laps = pd.read_parquet("data/raw/laps/season=2024/round=16/Q/laps.parquet")
telemetry = pd.read_parquet(
    "data/raw/telemetry/season=2024/round=16/Q/HAM/lap=12.parquet"
)
```

### Telemetria sem interpolação

O coletor usa `lap.get_car_data(pad=0, interpolate_edges=False)` e
`lap.get_pos_data(pad=0, interpolate_edges=False)`. Calcula `Distance` com
`add_distance()` no fluxo de carro e empilha os dois fluxos com `pandas.concat`,
preservando timestamps e canais. Não chama `lap.get_telemetry()` para exportar
telemetria, porque essa função combina e interpola os fluxos
([implementação oficial do FastF1](https://github.com/theOehrly/Fast-F1/blob/v3.8.3/fastf1/core.py)).

| `DataStream` | Canais típicos presentes | Canais ausentes nessa amostra |
| --- | --- | --- |
| `car` | Speed, RPM, nGear, Throttle, Brake, DRS, Distance | X, Y, Z, Status |
| `pos` | X, Y, Z, Status | Canais de carro e Distance |

`Time`, `SessionTime`, `Date` e `Source` são preservados. `DataStream` identifica
explicitamente o fluxo, e `Season`, `Round`, `Session`, `Driver` e `LapNumber`
identificam cada linha. Timestamps iguais nos dois fluxos continuam como duas
amostras. Os canais ausentes ficam nulos, sem preenchimento, normalização,
alinhamento ou reamostragem. A distância é uma estimativa integrada da velocidade
pelo FastF1, sem criar amostras artificiais nas bordas da volta.

Se apenas um fluxo estiver disponível, ele é salvo e a ausência do outro é
registrada como falha parcial. Esse arquivo existente também obedece ao skip;
use `--force` para tentar completá-lo. Se ambos faltarem, nenhum arquivo vazio
é criado. O manifesto conserva o histórico dessas falhas.

### Circuito

`session.get_circuit_info()` fornece os marcadores de curvas. São preservadas
todas as colunas de `corners`, incluindo `Number`, `Letter`, `X`, `Y`, `Angle` e
`Distance`. Não são exportados marcadores de fiscais ou rotação nesta versão.

`Distance` dos marcadores é estimada internamente pelo FastF1 quando há
telemetria carregada; sem ela, normalmente fica nula. A API pública usa uma
volta de referência internamente para essa anotação. O coletor de circuito não
usa a seleção de push laps nem implementa detecção de curvas. Os marcadores são dados
manuais do MultiViewer, com precisão limitada para fins de visualização
([fonte oficial](https://github.com/theOehrly/Fast-F1/blob/v3.8.3/fastf1/mvapi/data.py)).

O circuito é compartilhado entre sessões do mesmo GP/temporada. Para decidir o
skip, consideramos o circuito completo somente quando **todas as curvas** possuem
`Distance` numérico, finito e não negativo. Um arquivo vazio é incompleto.
Calculamos o total de curvas, a quantidade de distâncias válidas e o percentual
de cobertura (`100 × válidas / total`; zero quando não há curvas).

- Circuito existente com 100% de cobertura: skip normal com `force=False`.
- Coluna ausente ou pelo menos uma curva sem distância válida: circuito incompleto.
- Em uma execução posterior com `--telemetry`, o pipeline permite carregar a
  sessão mesmo quando os demais arquivos já existem. Se houver telemetria
  suficiente e o FastF1 melhorar a cobertura, somente `circuit.parquet` é
  regenerado automaticamente, sem precisar de `--force`. Uma melhoria parcial
  pode ser salva, mas o estado permanece `incomplete` até atingir 100%.
- Sem telemetria carregada suficiente ou sem melhoria, o arquivo existente é
  mantido e a incompletude é registrada.
- Nunca substituímos um circuito por outro com menos curvas, menos distâncias
  válidas ou percentual de cobertura menor, **inclusive com `--force`**.
- `--force` força uma nova tentativa e permite regravar com cobertura igual ou
  melhor. O comportamento dos demais artefatos permanece igual.

Sem `--telemetry`, uma sessão com os arquivos já presentes pode continuar sendo
ignorada: o log avisa sobre o circuito incompleto, sem carregar telemetria apenas
para tentar completá-lo. O manifesto registra `artifacts.circuit_distance_status`
como `complete`, `incomplete` ou `missing`, preservando o campo `circuit` de existência.
O campo `artifacts.circuit_distance_coverage` registra `total`, `valid`, `percent`
e `complete` para o arquivo efetivamente mantido no disco.

## Manifesto e logs

`data/raw/manifest.json` contém:

- `schema_version`, `updated_at` e `sessions`, indexadas como `2024/16/Q`;
- nomes conhecidos, data da última coleta bem-sucedida e última tentativa;
- existência real de metadados, voltas, circuito e quantidade de arquivos de telemetria;
- `attempts`, histórico com horários UTC, solicitação, status e falhas;
- contexto de cada erro: temporada, round, sessão, operação e mensagem, além
  de piloto, volta e fluxo quando aplicável.

Um evento não resolvido mantém o nome solicitado e `round: null`. O status
`skipped` indica que arquivos existentes foram reutilizados; não apaga falhas
históricas e não certifica completude dos canais ou qualidade científica dos dados.

Logs do projeto e FastF1 vão ao terminal e a `logs/collection.log`, com rotação
de 5 MB e três backups. Corrupção do manifesto ou impossibilidade de gravá-lo
interrompe a execução com erro explícito para preservar a auditabilidade.

Execute **um processo de coleta por raiz de dados**. O manifesto não tem lock
para escritores concorrentes; também não valida checksum de cada arquivo
preexistente. Se um artefato externo estiver corrompido, regenere com `--force`.
GPs futuros ou sem suporte da API podem falhar e serão registrados, sem nomes
de GPs ou regras de disponibilidade hardcoded.

Dados, cache, logs, ambiente virtual e arquivos de ferramentas são ignorados
pelo Git. Faça backup do dataset persistente conforme as necessidades da pesquisa.

## Processamento de classificação

O módulo `processing/qualifying_laps.py` lê exclusivamente os Parquets locais de
**Q**. Não carrega sessões FastF1, não acessa a rede ou o cache e não lê telemetria.
Todos os arquivos e o manifesto de `data/raw/` permanecem intactos.

```text
Entrada: data/raw/laps/season=2024/round=16/Q/laps.parquet
Saída:   data/processed/laps/season=2024/round=16/Q/qualifying_laps.parquet
```

**Todas as linhas e colunas originais são preservadas**, incluindo `Driver`,
`DriverNumber`, `Team`, `TrackStatus` e durações como `LapTime`. As decisões são
acrescentadas em novas colunas; não são removidas voltas lentas ou inválidas.

### Execução local

Comandos de uma linha na raiz do projeto:

```bash
python scripts/process_qualifying.py --season 2024 --round 16
python scripts/process_qualifying.py --season 2024 --round 16 --push-threshold 1.02
python scripts/process_qualifying.py --season 2024 --round 16 --force
python scripts/process_qualifying.py --season 2024 --all
python scripts/process_qualifying.py --help
```

Também funciona `python -m f1_analysis.processing.cli`. `--round` e `--all` são
mutuamente exclusivos; o processamento não possui `--event` ou `--session`.
`--all` descobre apenas rounds com `Q/laps.parquet` local, continua após falhas
individuais e registra os rounds processados, ignorados e com falha. Nenhum GP
ausente é baixado. Uma temporada sem raw local registra um aviso e retorna `0`.
Os códigos de saída são `0` para sucesso/skip, `1` para falhas e `2` para argumentos
inválidos. `--project-root` e `F1_ANALYSIS_ROOT` seguem a configuração da coleta.

Se a saída já existe, `force=False` faz skip. `--force` regenera apenas o arquivo
processed com escrita atômica. Alterações de threshold, regras ou metadados
exigem `--force`; o skip reutiliza as decisões e o threshold já salvos. Não há
atualização do manifesto raw. Logs e resumo reutilizam `logs/collection.log`,
identificados pelo módulo `f1_analysis.processing`.

### Identificação temporal de Q1/Q2/Q3

A coleta de **Q / Qualifying** persiste `qualifying_segments` em
`data/raw/sessions/season=YYYY/round=RR/Q/session.json`. A extração ocorre durante
o carregamento normal de voltas e status, sem exigir `--telemetry`. Não altera
FP1/FP2/FP3, Race, Sprint ou Sprint Qualifying.

O contrato consumido pelo processador continua sendo uma lista de objetos com:

| Campo | Conteúdo exigido |
| --- | --- |
| `segment` | Rótulo explícito `Q1`, `Q2` ou `Q3` |
| `start` | Corte de início, como duração textual no relógio de `LapStartTime` |
| `end` | Corte final exclusivo, como duração textual no mesmo relógio |

As durações podem usar ISO 8601 ou o formato de `pandas.Timedelta`; não são
horários UTC, nem minutos desde a data programada. O intervalo é `[start, end)`.
A atribuição usa `LapStartTime`; em out laps usa `PitOutTime`, pois o início
registrado da volta pode ainda estar nos boxes durante o segmento anterior.
Uma volta iniciada antes do encerramento pode terminar depois dele.

`collection/qualifying_segments.py` concentra a extração e a validação:

- **`timing_split_times`**: fonte preferida por
  `Laps.split_qualifying_sessions()`. O único acesso privado,
  `session._session_split_times`, fica em `_timing_starts()`, documentado para
  FastF1 3.8.3. O parser usa o contador de segmentos em `BestLapTimes` para
  produzir cortes **aproximados** de Q2/Q3 e define a origem de Q1 como zero.
  São valores efetivamente produzidos pelo timing para particionar voltas;
  não representam necessariamente o instante de pista liberada (`Started`).
  A sentinela interna de um dia indica segmento ausente e não é exportada.
- **`session_status`**: fallback quando o timing está ausente, inválido ou
  omite segmentos observados numa sequência confiável de status. Cada `Started`
  abre um novo segmento, exceto o reinício após `Aborted`, que continua o mesmo.
  `Finished` encerra esse estado: `Aborted → Finished → Started` permite o
  segmento seguinte. Transições ambíguas no fallback geram indisponibilidade.
- Cada intervalo termina no início do próximo; o último termina no último
  timestamp do status, como no FastF1. Exigimos um último status de encerramento
  ou interrupção (`Finished`, `Finalised`, `Ends` ou `Aborted`). As pausas e
  voltas de retorno após a bandeirada permanecem no intervalo do segmento.
  Um restart fica dentro de um único intervalo com o mesmo rótulo. O contrato
  também aceita múltiplos intervalos do mesmo segmento, se necessários no futuro.

Referências inspecionadas: [split_qualifying_sessions no FastF1 3.8.3](https://github.com/theOehrly/Fast-F1/blob/v3.8.3/fastf1/core.py)
e [parser de timing](https://github.com/theOehrly/Fast-F1/blob/v3.8.3/fastf1/_api.py).
Nenhum horário é estimado por duração regulamentar, ordem das voltas ou gaps.
Os limites não usam UTC, horário local ou `SessionDate`.

`qualifying_segments_source` registra a fonte. Também são salvos
`session_status`, somente com pares `time`/`status`, e
`qualifying_segments_collected_at` / `qualifying_segments_fastf1_version`, para
auditar a atualização sem perder a proveniência dos metadados originais.

Intervalos precisam ter duração positiva, estar em ordem e não se sobrepor.
Sessões canceladas ou interrompidas podem produzir apenas um ou dois segmentos;
nunca são fabricados três. Sem status utilizável, encerramento observado ou
fonte confiável de rótulos, são salvos `qualifying_segments: []` e fonte
`unavailable`, com aviso. Um histórico truncado que omita completamente um
segmento pode ser impossível de detectar; o fallback depende da integridade
das transições recebidas. Voltas fora dos intervalos, com tempo ausente ou
incoerente continuam desconhecidas no processamento.

Uma nova coleta de Q detecta JSON antigo sem limites, lista vazia, intervalos
inválidos ou fonte ausente e carrega a sessão para tentar completar esses campos,
mesmo com `force=False`. Nesse enriquecimento, os demais campos do JSON e os
Parquets existentes são preservados. Com limites válidos e fonte registrada,
o skip normal volta a funcionar sem `get_session`/`Session.load`. Não exigimos
três segmentos para o skip, pois uma sessão pode ter sido cancelada. Dados
indisponíveis permitem novas tentativas; para revisar intervalos já aceitos
após correções na fonte, use `--force`. Uma extração indisponível não apaga
limites válidos anteriores, inclusive com `--force`.

Depois da coleta, reprocessar continua sendo uma operação **inteiramente local**:

```bash
python scripts/collect_data.py --season 2024 --round 16 --session Q
python scripts/process_qualifying.py --season 2024 --round 16 --force
```

Se a coleta não conseguir obter os limites, o processador preserva a regra atual:
segmentos nulos, `unknown_qualifying_segment` e nenhuma candidata/push lap.
`IsBasicValid` continua disponível para auditoria.

### Validade e bandeiras

`IsBasicValid` exige tempo positivo, piloto identificado, `Deleted=False`,
`IsAccurate=True`, ausência de entrada/saída dos boxes e status de pista conhecido
sem bandeiras anormais. Os motivos acumulam-se, separados por `;`:

| Evidência | Motivo |
| --- | --- |
| `Deleted=True`; valor desconhecido | `deleted`; `unknown_deleted_status` |
| `IsAccurate=False`; valor desconhecido | `inaccurate`; `unknown_accuracy` |
| `PitInTime` / `PitOutTime` presentes | `in_lap` / `out_lap` |
| Coluna de boxes ausente | `missing_pit_in_data` / `missing_pit_out_data` |
| `LapTime` nulo / não positivo | `missing_lap_time` / `nonpositive_lap_time` |
| `FastF1Generated=True` | `generated_lap` |
| Número e sigla do piloto ausentes | `missing_driver` |
| `TrackStatus` contém `2` / `4` / `5` / `6` ou `7` | `yellow_flag` / `safety_car` / `red_flag` / `vsc` |
| Status ausente ou contém código sem semântica conhecida | `unknown_track_status` |

O código `1` significa pista liberada; `7` ainda indica VSC terminando. O código
`3` tem significado não documentado e fica desconhecido. Valores combinados,
como `12`, são tratados por todos os códigos presentes; `67` gera um único
motivo `vsc`. O mapeamento foi conferido no FastF1 3.8.3
([fonte oficial](https://github.com/theOehrly/Fast-F1/blob/v3.8.3/fastf1/_api.py)).
O status agregado da volta não informa o setor afetado nem o impacto exato;
a exclusão da análise principal é conservadora.

`IsValidForAnalysis` acrescenta às condições básicas **segmento conhecido e
condição DRY**. As demais exclusões são `unknown_qualifying_segment`, `wet_track`
e `unknown_track_condition`. Uma volta válida fora do threshold continua válida;
não recebe motivo de exclusão apenas por ser mais lenta.

### Condição de pista

- `SOFT`, `MEDIUM` e `HARD` são classificados como `DRY` por evidência do uso de
  slicks conhecidos. Isso é uma inferência operacional, não uma medição da pista.
- `INTERMEDIATE` e `WET` são classificados como `WET`.
- `Rainfall=True`, quando já presente na linha raw, prevalece e classifica como
  `WET`, mesmo com slicks. `Rainfall=False` sozinho não comprova pista seca.
- Compostos ausentes, desconhecidos ou fora da lista ficam `UNKNOWN`, salvo
  evidência de chuva. Isso inclui `UNKNOWN`, `TEST_UNKNOWN` e nomes históricos
  ainda não mapeados. Não são interpretados como secos por exclusão de `WET`.

`TrackConditionSource` registra a evidência usada. O raw atual não tem `Rainfall`
nem weather persistido; a inferência por slicks gera aviso. Slicks podem ser usados
em condições de transição, então essa classificação deve ser revista quando
houver informação meteorológica confiável. Não há coleta ou alinhamento de weather
nesta etapa.

### Push laps e auditoria

Depois da validade e da condição seca, calcula-se a menor `LapTime` por piloto
(preferindo `DriverNumber`, com sigla como alternativa) e segmento. Voltas
deletadas, sob bandeiras, com boxes ou condição desconhecida nunca definem essa
referência.

```text
IsPushLap = IsValidForAnalysis e LapTime <= BestLapTimeInSegment × threshold
LapTimeRatioToBest = LapTime / BestLapTimeInSegment
```

O padrão é `PUSH_LAP_THRESHOLD = 1.02`: uma referência de 90 s permite até 91,8 s,
inclusive. Pode haver várias push laps do mesmo piloto no mesmo segmento.
**102% é um parâmetro inicial de pesquisa, a ser avaliado metodologicamente no
TCC, não uma verdade universal.** A CLI aceita multiplicadores finitos `>= 1`.

| Coluna nova | Significado / tipo |
| --- | --- |
| `QualifyingSegment` | `Q1`/`Q2`/`Q3` ou nulo; string |
| `QualifyingSegmentSource` | `session_metadata` ou `unknown`; string |
| `TrackCondition` | `DRY`, `WET` ou `UNKNOWN`; string |
| `TrackConditionSource` | Evidência de composto/chuva, ou `unknown`; string |
| `IsBasicValid` | Passou pelos critérios básicos; booleano |
| `IsValidForAnalysis` | Candidata válida, seca e com segmento conhecido; booleano |
| `IsPushLap` | Candidata dentro do threshold; booleano |
| `ExclusionReason` | Todos os motivos de invalidade, ou string vazia |
| `BestLapTimeInSegment` | Melhor candidata do piloto/segmento; duração ou nulo |
| `LapTimeRatioToBest` | Razão para candidatas válidas; número anulável |
| `PushLapThreshold` | Multiplicador efetivamente utilizado; número |

`BestLapTimeInSegment` também pode aparecer nas linhas inválidas do mesmo grupo
para auditoria; `LapTimeRatioToBest` fica nulo nessas linhas. Assim, uma volta
deletada mais rápida não gera um ratio abaixo de 1 no conjunto de candidatas.
Grupos sem candidatas e segmentos desconhecidos têm referência nula.

Checks em runtime impedem ratio abaixo de 1 nas candidatas (tolerância `1e-9`),
push sem validade/segmento/condição seca e candidatas sem referência. Tipos
temporais incompatíveis causam erro explícito; `LapTime` original não vira string.
Não há testes automatizados.

O retorno de `process_qualifying_event` e os logs incluem status, caminho, total
de voltas, válidas básicas, válidas/inválidas para análise, push laps, contagens
de Q1/Q2/Q3/desconhecido, condição de pista, motivos e threshold salvo.

```python
from f1_analysis.processing.qualifying_laps import process_qualifying_event

summary = process_qualifying_event(2024, 16, push_threshold=1.02)

# A seleção física fica para o consumidor; o Parquet preserva todas as linhas.
import pandas as pd

laps = pd.read_parquet(summary["path"])
push_laps = laps.loc[laps["IsPushLap"]]
```

Com limites persistidos e candidatas válidas, a saída identifica as push laps
por piloto e número de volta. O fluxo `collect_push_telemetry.py` consome essa
seleção para persistir telemetria. O processamento espacial permanece futuro.

### Validação manual em Monza 2024, round 16, Q

Em 2026-09-09, a coleta sem telemetria foi executada com o cache oficial em modo
offline, sem `--force`. O JSON antigo foi enriquecido com este trecho real:

```json
{
  "qualifying_segments": [
    {"segment": "Q1", "start": "0 days 00:00:00", "end": "0 days 00:38:01.643000"},
    {"segment": "Q2", "start": "0 days 00:38:01.643000", "end": "0 days 01:01:02.199000"},
    {"segment": "Q3", "start": "0 days 01:01:02.199000", "end": "0 days 01:18:38.355000"}
  ],
  "qualifying_segments_source": "timing_split_times"
}
```

Também foram persistidas as 11 transições de status. Q1 começa no zero definido
pelo parser; Q3 termina no timestamp de `Finalised`/`Ends`. O reprocessamento com
`--force` e conexões de rede bloqueadas retornou `0` e salvou:

| Medida | Parquet atual | Conferência anterior em memória (`Started`/`Finished`) |
| --- | ---: | ---: |
| Q1 | 123 | 119 |
| Q2 | 94 | 89 |
| Q3 | 59 | 53 |
| Desconhecidas | 0 | 15 |
| Validade básica / válidas para análise | 80 / 80 | 80 / 80 |
| Push laps | 75 | 75 |

A comparação por `DriverNumber`/`LapNumber` coincidiu com
`session.laps.split_qualifying_sessions()` nas **276 voltas**. As 15 voltas
adicionadas aos segmentos são in laps iniciadas após `Finished`: 4 em Q1, 5 em
Q2 e 6 em Q3. Continuam inválidas, e o conjunto das 75 push laps é exatamente
o mesmo da conferência anterior. HAM/RUS/LEC/VER têm 5/5/7/5 push laps. Os 45
grupos piloto/segmento têm melhor ratio `1.0`; 5 candidatas não são push.

Foram inspecionadas as transições nos quatro pilotos. Por exemplo, HAM volta 7
tem `LapStartTime=00:31:22.787` e `PitOutTime=00:44:06.291`, sendo atribuída a Q2;
HAM volta 13 tem `LapStartTime=00:57:51.096` e `PitOutTime=01:04:39.678`, sendo
atribuída a Q3. O uso de `PitOutTime` evita reter essas out laps no segmento anterior.

O fallback foi conferido **somente em memória**, retirando o acesso aos splits
do timing e usando os mesmos status reais: produziu 123/94/59 e 75 push laps,
também compatíveis com o método oficial. Monza não possui red flags nessa
sequência; o tratamento de reinícios foi revisado no código do FastF1, sem
validação empírica com uma sessão interrompida nesta tarefa.

As 276 linhas e 31 colunas originais foram preservadas em valores e tipos. A
coleta alterou somente o JSON de Monza 2024 e o manifesto entre os 79 arquivos
raw encontrados; a segunda coleta fez skip sem carregar a sessão, preservando
bytes e timestamps dos artefatos e registrando somente a tentativa no manifesto.
O processamento preservou hashes e timestamps de **todos** os arquivos raw,
incluindo o manifesto. O raw de 2026 não foi alterado. As 276 voltas continuam
DRY por composto SOFT, sem confirmação meteorológica. Não houve alteração nas
regras de validade ou no threshold `1.02`. Ruff e verificações manuais foram usados;
nenhum teste automatizado foi criado.

## Coleta de telemetria das push laps

Este é o fluxo recomendado para a análise do TCC:

```text
collect_data.py → raw/laps/.../Q/laps.parquet
process_qualifying.py → processed/laps/.../Q/qualifying_laps.parquet
IsPushLap == True → collect_push_telemetry.py → raw/telemetry/.../Q/<piloto>/lap=N.parquet
```

```bash
python scripts/collect_data.py --season 2024 --round 16 --session Q
python scripts/process_qualifying.py --season 2024 --round 16 --force
python scripts/collect_push_telemetry.py --season 2024 --round 16
python scripts/collect_push_telemetry.py --season 2024 --round 16 --force
python scripts/collect_push_telemetry.py --season 2024 --all
python scripts/collect_push_telemetry.py --help
```

Também funciona `python -m f1_analysis.collection.push_telemetry_cli`. A CLI aceita
`--project-root` e respeita `F1_ANALYSIS_ROOT`, como as outras etapas. Não recebe
lista de pilotos, threshold ou modalidade de sessão: consome exclusivamente Q
e seleciona todos os pilotos com `IsPushLap=True` no arquivo atual.

`--all` descobre somente rounds canônicos com
`data/processed/laps/season=YYYY/round=RR/Q/qualifying_laps.parquet`. Não consulta
calendário, não baixa voltas ausentes e não executa o processamento. Continua
após falhas individuais de seleção, carregamento ou telemetria. Falhas de escrita
do manifesto interrompem o lote para preservar a auditoria.

### Fonte da seleção e invariantes

O processed é lido antes de carregar FastF1. O coletor não recalcula validade,
condição de pista, Q1/Q2/Q3, melhor volta, threshold ou push lap, nem regrava
processed, `session.json`, raw laps ou circuito. O SHA-256 do arquivo lido é
registrado para identificar exatamente a versão consumida.

O esquema exige `IsPushLap` booleano sem nulos, `LapNumber`, `QualifyingSegment`
e pelo menos `DriverNumber` ou `Driver`. Uma push lap é recusada individualmente
se violar `IsValidForAnalysis=True`, `IsBasicValid=True` ou `IsAccurate=True`,
quando essas colunas existem. A ausência dessas colunas gera aviso de que o
check redundante não pôde ser feito. `IsAccurate=True` já é requisito upstream;
o novo fluxo apenas confere a decisão persistida. Segmento nulo/inválido,
identidade inválida ou Season/Round/Session incompatíveis, quando presentes
na linha, também são erros explícitos. As outras push laps podem continuar.

Duplicatas de `DriverNumber + LapNumber` ou `Driver + LapNumber` são recusadas,
inclusive se uma linha é push e a duplicata não é. Nenhuma linha é escolhida
arbitrariamente nem corrigida no processed. `12.0` é aceito como volta 12;
frações, booleanos, nulos e valores não finitos são rejeitados.

Com zero push laps num arquivo válido, a execução avisa e termina sem carregar
FastF1. Se todos os arquivos selecionados já existem, a sessão também não é
carregada: cada arquivo é inspecionado localmente. Código de saída: `0` para
sucesso/skip, `1` para falhas ou resultados parciais, `2` para argumentos inválidos.

### Identificação, extração e proveniência

Voltas pendentes são localizadas em `session.laps` por `DriverNumber + LapNumber`.
`Driver` verifica a consistência da sigla e serve de fallback quando o processed
não tem número. Um número informado sem correspondência não é substituído
silenciosamente pela sigla. Zero correspondências gera `missing_selected_lap`;
mais de uma gera `ambiguous_selected_lap`. Aliases que revelem duplicatas depois
da carga também são recusados antes da extração. Uma sessão carregada precisa
corresponder à temporada, round e Q solicitados.

O coletor reutiliza `raw_lap_telemetry()` e a escrita atômica existentes:
`get_car_data(pad=0, interpolate_edges=False)`,
`get_pos_data(pad=0, interpolate_edges=False)` e `add_distance()` no fluxo car.
Os streams são empilhados com `DataStream`, sem merge temporal, interpolação,
resampling, preenchimento ou normalização. Tempos conservam os tipos originais;
não são convertidos para strings ou segundos. `lap.get_telemetry()` não é usado.

**Selecionar a persistência não limita necessariamente o download:** o FastF1
pode carregar/baixar internamente os fluxos de toda a sessão com `telemetry=True`.
O novo fluxo extrai e grava somente as voltas pendentes da seleção atual.

Novos Parquets usam a árvore existente `data/raw/telemetry` e acrescentam
colunas constantes `Season`, `Round`, `Session`, `Driver`, `DriverNumber`,
`LapNumber`, `QualifyingSegment` e `PushLapThreshold` (nulo se indisponível).
O diretório usa a sigla do processed, ou o número quando a sigla não existe.
Identificadores complementares ausentes são preenchidos pelo match FastF1
quando disponíveis, sem modificar o processed.

Arquivos genéricos antigos podem não conter as novas colunas e são reutilizados
se sua identidade física e seus streams forem verificáveis. A associação desses
arquivos à seleção atual fica registrada por volta no manifesto; não são
reescritos somente para acrescentar proveniência. Segmento/threshold gravados
numa telemetria antiga descrevem sua coleta original. O processed vigente
continua determinando a seleção analítica atual.

### Skip, force e disponibilidade

- Sem force, cada arquivo selecionado existente faz skip. A existência de uma
  volta não impede coletar as outras ausentes. Nenhum arquivo fora da seleção é
  solicitado para persistência.
- Com `--force`, somente as push laps atuais são regeneradas. Arquivos antigos
  que deixaram de ser push continuam no raw. Não há prune ou deleção automática.
- `complete` exige amostras `car` e `pos`; `partial` indica só um desses streams;
  `failed` indica rejeição, ausência de ambos, arquivo inválido ou falha da operação.
  Essa classificação não certifica frequência, qualidade de cada canal ou
  precisão espacial.
- Arquivo parcial existente continua obedecendo ao skip e é relatado como
  parcial, com aviso para usar `--force`. Arquivo ilegível ou de identidade
  incompatível é relatado como falha; não é regravado sem force.
- Se ambos os streams faltarem, nenhum Parquet vazio é criado. Escrita com falha
  preserva a versão anterior, mesmo que a tentativa seja reportada como failed.

### Resumo e manifesto

`collect_push_telemetry()` retorna identificação da sessão, `status`, caminho e
hash da seleção, `selection_threshold`, erros e registros por volta em `laps`.
O manifesto registra `operation: push_telemetry` em `attempts`, distinguindo o
fluxo seletivo das coletas genéricas. A entrada da sessão também mantém um
resumo compacto em `push_telemetry`, com horário da última conferência.

| Campo | Significado |
| --- | --- |
| `selected_laps` / `selected_drivers` | Push laps solicitadas e pilotos identificáveis |
| `already_available` | Arquivos completos reutilizados sem regravação |
| `skipped` | Todos os arquivos reutilizados, inclusive parciais/inválidos |
| `collected` | Arquivos escritos nesta execução, inclusive parciais |
| `available` | Voltas verificadas como completas nesta tentativa |
| `partial` / `failed` | Voltas parciais ou com falha/rejeição nesta tentativa |
| `missing_selected_laps` / `ambiguous_selected_laps` | Falhas de correspondência no FastF1 |

Contadores de ação e de disponibilidade se sobrepõem: um arquivo pode ser
`collected` e `partial`, por exemplo. O manifesto é uma fotografia da tentativa,
associada ao hash do processed; nunca decide a seleção e pode ficar desatualizado
após reprocessamento ou alterações externas nos arquivos. Continue usando apenas
um processo de coleta por raiz de dados.

### Validação manual da coleta seletiva: Monza 2024

Executada com FastF1 3.8.3 e cache offline, usando o processed existente com
276 voltas, 80 válidas e **75 push laps de 20 pilotos**, threshold 1.02.

| Execução | Selecionadas | Já completas/reutilizadas | Gravadas | Completas | Partial / failed / missing / ambiguous |
| --- | ---: | ---: | ---: | ---: | --- |
| Primeira, sem force | 75 | 10 | 65 | 75 | 0 / 0 / 0 / 0 |
| Repetição sem force | 75 | 75 | 0 | 75 | 0 / 0 / 0 / 0 |
| Com force | 75 | 0 | 75 | 75 | 0 / 0 / 0 / 0 |
| `--all` para 2024 | 75 | 75 | 0 | 75 | 0 / 0 / 0 / 0 |

Quantidade por piloto: ALB=6, ALO=3, BOT=1, COL=1, GAS=4, HAM=5, HUL=5,
LEC=7, MAG=3, NOR=4, OCO=4, PER=5, PIA=5, RIC=3, RUS=5, SAI=5, STR=1,
TSU=1, VER=5, ZHO=2. A inspeção manual confirmou:

| Piloto | Push Q1 | Push Q2 | Push Q3 |
| --- | --- | --- | --- |
| HAM | 2 | 8, 11 | 14, 17 |
| RUS | 2 | 8, 11 | 14, 17 |
| LEC | 2, 5 | 8, 11, 14 | 17, 20 |
| VER | 2 | 8, 11 | 14, 17 |

Antes havia 36 telemetrias: 10 selecionadas e 26 fora da seleção. A primeira
execução acrescentou exatamente os 65 arquivos selecionados ausentes. Os 26
antigos não selecionados mantiveram hashes e timestamps, inclusive após force.
O raw de Monza agora possui **101 arquivos de telemetria, dos quais 75 pertencem
à seleção atual**. Nenhuma volta não push foi criada pelo novo fluxo.

Os 75 arquivos foram lidos para conferir car/pos, identidade e tipos de
`Time`, `SessionTime` e `Date`; `Distance` permanece nula nas amostras pos.
A repetição foi conferida com bloqueio da função de carregamento FastF1 e fez
skip. `--all` encontrou somente round 16 no processed de 2024. Force alterou
exatamente as 75 telemetrias selecionadas e o manifesto, sem criar ou remover
arquivos. Todos os processed, metadados de sessão, raw laps e circuitos foram
preservados. Os resultados são dos arquivos persistidos, não apenas em memória.
Após force, as oito colunas de identidade/proveniência foram conferidas nos 75
Parquets. Ruff check e format --check passaram. Não foram criados testes automatizados.

## Processamento temporal e eventos de frenagem — Etapas 4 e 4.1

`processing/telemetry/` lê somente a seleção vigente de
`data/processed/laps/season=YYYY/round=RR/Q/qualifying_laps.parquet` e as
telemetrias raw correspondentes a `IsPushLap=True`. Não recalcula validade,
Q1/Q2/Q3 ou threshold. A leitura e validação da seleção e das identidades são
compartilhadas com a coleta em `utils/push_selection.py`, sem dependência de
FastF1. Com apenas DriverNumber, aliases são resolvidos pelos arquivos locais;
zero ou múltiplas correspondências são reportados. Arquivos fora da seleção
não geram eventos. Segmento e seleção vêm do processed atual.

```bash
python scripts/process_telemetry_events.py --season 2026 --round 13
python scripts/process_telemetry_events.py --season 2026 --round 13 --force
python scripts/process_telemetry_events.py --season 2026 --all
python scripts/process_telemetry_events.py --season 2026 --round 13 --max-gap-seconds 1.0
```

`--all` descobre somente os rounds com qualifying processed local.
`--project-root` e `F1_ANALYSIS_ROOT` seguem as configurações existentes.
O argumento antigo `--position-warning-ms` continua aceito e registrado na
proveniência, mas não tem efeito sobre janelas: não se calcula mais nearest
ou delta de uma posição representativa. Mudar esse argumento ainda invalida
o fingerprint, para manter o registro consistente com os parâmetros fornecidos.
Não há carga de sessão, importação de FastF1, uso de cache ou acesso à rede.
Saídas da sessão:

```text
data/processed/events/season=YYYY/round=RR/Q/
    braking_events.parquet
    processing.json
```

### Streams e relógios

Carro e posição são separados por `DataStream` em memória, preservando a ordem
e os índices posicionais das linhas do Parquet raw. Isso evita transformar uma
posição interpolada em observação ou aumentar artificialmente a resolução.
Não há reamostragem, smoothing, preenchimento, ordenação corretiva ou remoção
silenciosa de amostras. A auditoria inclui quantidades, campos/tipos, canais
ausentes ou inválidos, tempos ausentes, duplicatas, retrocessos e gaps.

O relógio preferido é `SessionTime`. A associação exige uma origem constante
e comum entre streams, conferida por `Date - SessionTime` e/ou
`Time - SessionTime`; qualquer contradição observada impede o match.
`Time` só pode substituir um SessionTime inutilizável com origem compartilhada
comprovada por `Date - Time` e sem contradição conhecida. Sem prova, eventos
do carro ainda podem ser detectados, mas ficam sem associação espacial.
A margem numérica de comparação de origens é 1 microssegundo, sem significado
de precisão espacial.

As durações mantêm seu tipo original na entrada e viram segundos por
`.dt.total_seconds()` apenas no resultado. `*SessionTimeSeconds` identifica
explicitamente o tempo de sessão; `*LapTimeSeconds` conserva o `Time` relativo
à volta. `TimeReference` indica o relógio validado usado na detecção, duração,
gaps e seleção das janelas. No fallback existente para Time, os limites de
SessionTime inutilizáveis ficam nulos; tempo de volta nunca é renomeado como
tempo de sessão. Os dois referenciais permanecem no schema.
Duplicatas ou retrocessos inutilizam o relógio afetado; não são corrigidos.
Posição com timestamps ausentes não é usada no match. Tempo ou Brake ausente
no carro interrompe a sequência observável.

### Transições e episódios

`False → True` gera BrakeStart entre a última amostra False e a primeira True.
`True → False` gera BrakeEnd entre a última True e a primeira False.
Os limites são observações, e a largura de cada intervalo é
`Latest − Earliest`. O instante exato da transição permanece
desconhecido. Para episódios completos:

```text
BrakeDurationMinSeconds = BrakeEndEarliestSessionTimeSeconds - BrakeStartLatestSessionTimeSeconds
BrakeDurationMaxSeconds = BrakeEndLatestSessionTimeSeconds - BrakeStartEarliestSessionTimeSeconds
```

No fallback validado para Time, a mesma diferença usa os limites relativos à
volta. São durações compatíveis com as observações, não intervalos estatísticos
de confiança. Esses limites pressupõem que não houve pulsos adicionais invisíveis entre
amostras consecutivas. A telemetria amostrada não permite provar continuidade
física nem detectar todos os pulsos menores que o intervalo de aquisição.
Brake é booleano; esta etapa não classifica a intensidade da frenagem.

Primeira amostra True, última amostra True, valores desconhecidos e gaps geram
episódios incompletos, com limites não observados e durações nulos. O status e
`EventLimitations` indicam a causa. Os índices raw dos primeiros/últimos True
observados permitem recuperar seus tempos, mesmo nesses fragmentos. As quatro
colunas temporais redundantes First/LastObservedBrake foram removidas após
conferir essa recuperação nos episódios completos e incompletos.
Pulsos curtos não são unidos ou descartados.
`--max-gap-seconds`, inicialmente **1,0 s**, define uma política operacional:
intervalos maiores interrompem a continuidade. Não é uma propriedade física
validada; mudar esse parâmetro pode alterar contagens e completude.

### Schema de eventos — versão 2, Etapa 4.1

A saída tem **32 colunas principais**, incluindo duas listas nativas
`list<struct<...>>`. Continua sendo um único Parquet da sessão, com uma linha por
episódio. O detector, a seleção científica e as regras de censura permanecem os
mesmos; a representação de posições agora cobre toda a janela observada.
Nomes antigos BrakeOn/BrakeOff, coordenadas individuais Before/After/Nearest,
PositionMatchStatus e PositionTimeDeltaMs não fazem parte do novo schema.

| Coluna(s) | Significado |
| --- | --- |
| `Season`, `Round`, `Session` | Temporada, número do GP e sessão Q |
| `Driver`, `DriverNumber` | Sigla e número do piloto; o número permanece string |
| `LapNumber`, `QualifyingSegment` | Volta e segmento da seleção processed vigente |
| `EventNumber` | Número do episódio dentro da volta; não identifica curva |
| `TimeReference` | Relógio validado: SessionTime ou fallback Time |
| `EventStatus`, `EventLimitations` | Completude e motivos de censura existentes, preservados; tokens de qualidade car acrescentados ao final (ver Etapa 5.2) |
| `FirstObservedBrakeCarRawRowIndex` | Índice raw do primeiro True observado |
| `LastObservedBrakeCarRawRowIndex` | Índice raw do último True observado |
| `BrakeStartEarliestSessionTimeSeconds`, `BrakeStartEarliestLapTimeSeconds` | Último False antes do acionamento, nos dois relógios |
| `BrakeStartLatestSessionTimeSeconds`, `BrakeStartLatestLapTimeSeconds` | Primeiro True, nos dois relógios |
| `BrakeEndEarliestSessionTimeSeconds`, `BrakeEndEarliestLapTimeSeconds` | Último True antes da liberação, nos dois relógios |
| `BrakeEndLatestSessionTimeSeconds`, `BrakeEndLatestLapTimeSeconds` | Primeiro False após a liberação, nos dois relógios |
| `BrakeDurationMinSeconds`, `BrakeDurationMaxSeconds` | Limites da duração; nulos nos episódios sem limites suficientes |
| `BrakeStartCarSampleGapMs` | Gap entre último False e primeiro True |
| `BrakeEndCarSampleGapMs` | Gap entre último True e primeiro False |
| `BrakeEpisodeMaxCarSampleGapMs` | Maior gap entre pares consecutivos True → True do fragmento observado |
| `BrakeStartPositions`, `BrakeEndPositions` | Listas das posições observadas nas janelas de início/fim |
| `BrakeStartPositionWindowStatus`, `BrakeEndPositionWindowStatus` | Cobertura e limitações de cada janela |
| `BrakeStartPositionWindowMaxGapMs`, `BrakeEndPositionWindowMaxGapMs` | Maior gap entre posições consecutivas de cada lista |

Todos os índices são posições **zero-based no Parquet raw empilhado**, antes da
separação car/pos. Inteiros usam int64, tempos/gaps/coordenadas usam float64 e
rótulos usam string no schema Arrow. Campos indisponíveis são nulos.

O máximo interno car **exclui** os gaps das transições e aqueles que separaram
fragmentos por ultrapassar `max_gap_seconds`. Ele é nulo quando há só um True,
pois não existe um par interno para medir; não é substituído por zero. Os gaps
das transições também são nulos quando a respectiva transição não foi observada.
Essa interpretação não muda EventStatus ou EventLimitations.

### Janelas de posições observadas

Para cada intervalo fechado `[Earliest, Latest]`, são armazenados, em ordem:

1. `before`: a última posição **estritamente anterior** a Earliest, se existir.
2. `inside`: **todas** as posições dentro do intervalo, incluindo coincidências
   com os limites, sem limite arbitrário de quantidade.
3. `after`: a primeira posição **estritamente posterior** a Latest, se existir.

Não há seleção de uma posição representativa. Ambas as listas têm exatamente
o mesmo tipo de elemento, definido explicitamente em PyArrow:

| Campo do elemento | Tipo Arrow | Significado |
| --- | --- | --- |
| `Role` | string | before, inside ou after |
| `RawRowIndex` | int64 | Posição original da linha pos no raw |
| `SessionTimeSeconds` | float64 | SessionTime original convertido em segundos |
| `LapTimeSeconds` | float64 | Time original convertido em segundos |
| `X`, `Y`, `Z` | float64 | Coordenadas nas unidades originais |
| `DeltaFromPreviousMs` | float64 | Gap desde a posição anterior **dentro da lista**; nulo na primeira |
| `Status` | string | Status original, como OnTrack |

Não se arredondam timestamps, interpolam posições ou criam novas amostras.
A mesma posição real pode aparecer em janelas de eventos distintos; não se
duplica uma amostra dentro da mesma janela. `WindowMaxGapMs` é nulo quando há
menos de duas posições. Coordenadas ausentes/inválidas ficam nulas, com aviso;
o registro da amostra e seu índice são preservados.

| WindowStatus | Interpretação |
| --- | --- |
| `covered` | Existem vizinhas estritas antes e depois do intervalo |
| `partial_coverage` | Falta pelo menos uma dessas vizinhas; preserva todas as disponíveis |
| `unobserved_transition` | Sem limites observados: lista nula |
| `no_position_samples` | Transição delimitada, mas stream pos vazio: lista vazia `[]` |
| `invalid_pos_timestamps`, `unverified_clock_origin`, `no_car_clock` | Não é possível selecionar com segurança: lista nula |
| Sufixo `;data_gap` | Há gap > max_gap_seconds na lista, mesmo com ambas as extremidades |
| Sufixos `;invalid_coordinates`, `;invalid_position_status` | Defeitos nos canais observados; amostras continuam na lista |

Os sufixos podem coexistir. `covered` informa cobertura, **não precisão**.
Lista nula significa janela indeterminável; lista vazia significa janela
definida sem posições disponíveis. Episódios incompletos continuam no Parquet;
se uma transição foi observada e a outra não, apenas a não observada fica nula.

**A janela não determina o ponto exato de acionamento/liberação do freio.**
Persistem a incerteza entre amostras e as limitações da fonte. `Distance`
integrado não é usado; não se calcula distância de frenagem nem se substitui
distância percorrida por uma reta entre coordenadas.

### Persistência, auditoria e reexecução

Não há novos arquivos por piloto, posição ou transição. O schema Arrow explícito
é usado mesmo para datasets vazios ou colunas inteiramente nulas, sem serializar
as listas como texto JSON. `processing.json` registra parâmetros, hashes,
versões, contagens e qualidade por volta, inclusive falhas/voltas sem eventos.
A escrita reutiliza o mecanismo atômico existente.

Os antigos indicadores de nearest foram substituídos por contagens dos status
das janelas, listas nulas/vazias, janelas com inside, gaps e total de referências
de posições. `median_position_window_max_gap_ms` é a mediana dos máximos por
janela com pelo menos duas posições. O percentual de transições com ambas as
vizinhas usa todas as transições observadas como denominador e inclui janelas
com aviso de gap; não é percentual de posições precisas. Não há quality score.

Sem force, só há skip se coincidirem o hash da seleção, hashes dos raw
consultados (incluindo ausências), parâmetros e versão do algoritmo, e se o
hash da saída conferir com o JSON. Qualquer mudança regenera automaticamente.
`--force` sempre regenera. Cada escrita é atômica; o JSON é gravado depois do
Parquet e identifica seu hash, permitindo detectar uma execução interrompida.
Ao mudar a metodologia em código, atualize `ALGORITHM_VERSION`.
Na Etapa 4.1, `ALGORITHM_VERSION=2` e `SCHEMA_VERSION=2` invalidaram automaticamente
a saída antiga de 73 colunas. A versão de schema também fica nos metadados Arrow.
Desde a marcação de qualidade car (2026-11-11), o freio usa `ALGORITHM_VERSION=3`
com schema 2: a detecção é idêntica e só `EventLimitations` recebe tokens.
Use um processo por sessão/raiz; não há lock para escritores concorrentes.

`success` indica ausência de limitações registradas; `partial` preserva resultados
com gaps, episódios incompletos ou limitações das janelas; `failed`
indica impossibilidade de processar as voltas. Esses estados não são notas de
qualidade científica. A CLI retorna **0** para sucesso (ou seu skip), **1** para
partial/failed, inclusive no skip, e **2** para argumentos inválidos.
Raw, manifesto e qualifying processed permanecem intactos.

### Conferência da Etapa 4.1: Monza 2026, round 13, Q

Em 2026-11-09, foram regenerados os 675 episódios das mesmas 96 push laps,
agora com **32 colunas**: 654 completos e 21 incompletos. A comparação com a
saída anterior encontrou **zero alterações** nas identidades, números dos
episódios, status, limitações, oito limites temporais e durações. Os tempos
First/Last removidos foram reconstruídos pelos índices raw, incluindo todos
os incompletos. Há 72 fragmentos com só um True e máximo interno nulo.

As listas contêm 4.145 referências de posições reais em 1.329 janelas
observáveis. Dessas, 1.145 têm inside (até três nesta sessão); cinco têm gap
relevante e mantêm todas as posições com `covered;data_gap`. As outras 1.324
são `covered`. Há 21 listas nulas por transição não observada e nenhuma vazia.
Todas as janelas observáveis têm ambas as vizinhas estritas; não houve caso
real de `partial_coverage` por ausência de vizinha nesta sessão. Mediana dos
máximos de gap por janela: 340 ms; maior gap: 1.180 ms.

HAM, volta 14, episódio 1: início **8,493–8,693 s**, fim **11,573–11,773 s**,
duração **2,880–3,280 s**, gaps de início/fim **200/200 ms**, máximo interno
**480 ms**. A janela inicial é:

| Role | RawRowIndex | SessionTime (s) | LapTime (s) | X | Y | Z | Gap anterior (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| before | 63 | 4397,616 | 8,454 | −716 | 6967 | 1911 | nulo |
| after | 66 | 4397,976 | 8,814 | −687 | 7313 | 1913 | 360 |

Ambas têm Status=OnTrack. O Z=1911 da primeira posição foi confirmado no raw;
o exemplo fornecido na solicitação era ilustrativo. No fim desse episódio,
a posição em 11,573 s pertence a inside por coincidir com Earliest; a vizinha
before estrita é a de 11,313 s, e after é a de 11,853 s.

Exemplo com várias inside: GAS, volta 2, episódio 6, liberação entre
73,056 e 73,455 s:

| Role | RawRowIndex | SessionTime (s) | LapTime (s) | X | Y | Z | Gap anterior (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| before | 557 | 1320,234 | 72,966 | 792 | −5258 | 1844 | nulo |
| inside | 559 | 1320,434 | 73,166 | 742 | −5368 | 1844 | 200 |
| inside | 560 | 1320,654 | 73,386 | 676 | −5476 | 1844 | 220 |
| after | 563 | 1320,914 | 73,646 | 536 | −5626 | 1842 | 260 |

NOR, volta 3, episódio 5: a janela de fim conserva posições em 57,037 e
58,157 s apesar do gap de 1.120 ms, com `covered;data_gap`. HAM, volta 8,
episódios 1 e 2: o fim do primeiro e o início do segundo permanecem não
observados pelo gap car; suas listas são nulas e os índices True preservados.

Todas as 4.145 referências, roles, vizinhas estritas, amostras inside e gaps
foram conferidos contra o raw, sem divergências ou duplicatas artificiais.
PyArrow e Pandas preservaram valores e listas na leitura; Pandas retorna
arrays de dicionários nas células, enquanto `Table.to_pylist()` retorna listas
Python. O roundtrip Pandas → Arrow com schema explícito preservou os valores.

A sessão continua `partial`, código 1, agora com 69 voltas com limitações e
27 sem avisos. Essa diferença no resumo decorre da auditoria de janelas, que
substituiu os avisos antigos de nearest; os **status dos episódios não mudaram**.
Os 101 arquivos raw/seleção conservaram hashes e mtimes. Foram conferidos
invalidação automática da versão 1, skip, force, --all e compatibilidade do
parâmetro antigo, com rede, cache e FastF1 bloqueados. Ruff passou; não foram
criados testes automatizados. Casos de stream pos vazio, relógio inválido ou
vizinha ausente não ocorreram nos dados reais e foram revisados em código.

### Conferência histórica da Etapa 4, schema versão 1

Os números de nearest e nomes de colunas abaixo descrevem a validação de
2026-10-14. Essa representação foi substituída pela Etapa 4.1 acima.

Foram persistidos **675 episódios** de 96 push laps: 654 completos e 21
incompletos. Car/pos somam 29.783/30.688 amostras, sem timestamps ausentes,
duplicados ou retrocessos. Há 65 gaps car e 50 gaps pos superiores a 1 s.
Os incompletos incluem 10 sem início devido a gap, 10 sem fim devido a gap e
1 iniciado antes da primeira amostra. Fragmentos separados por gap não
representam necessariamente frenagens físicas diferentes.

| Medida | HAM, volta 14 | LEC, volta 17 |
| --- | ---: | ---: |
| Amostras car / pos | 309 / 313 | 307 / 311 |
| Episódios completos / incompletos | 7 / 0 | 8 / 0 |
| Mediana do intervalo car | 240 ms | 240 ms |
| Primeiro BrakeOn, relativo à volta | [8,493; 8,693] s | [8,335; 8,735] s |
| Primeiro BrakeOff, relativo à volta | [11,573; 11,773] s | [11,495; 11,775] s |
| Duração mínima / máxima | 2,880 / 3,280 s | 2,760 / 3,440 s |
| Posição XYZ associada ao início | (−687; 7313; 1913) | (−697; 7185; 1912) |
| Delta pos − primeiro True | +121 ms | 0 ms |
| Posição XYZ associada ao fim | (−303; 8321; 1920) | (−380; 8307; 1920) |
| Delta pos − primeiro False | +80 ms | +21 ms |
| Mediana / máximo do delta absoluto, todos os eventos | 80 / 180 ms | 70,5 / 219 ms |

As referências anteriores foram reproduzidas sem hardcode. HAM tem origem da
volta em SessionTime=4389,162 s e LEC em 4386,760 s. Portanto, o primeiro
BrakeOn usa [4397,655; 4397,855] e [4395,095; 4395,495] nos campos principais,
respectivamente; os campos relativos mantêm os valores da tabela.

Das 1.329 transições observadas na sessão, 1.324 têm posição (99,62%); cinco
ficam sem associação por gap de posição. Mediana/máximo do delta absoluto:
66/246 ms. Há 112 matches acima do aviso de 150 ms. A sessão retorna `partial`
(código 1), com 86 voltas com avisos e 10 sem avisos; nenhuma volta foi rejeitada.
Todas as posições salvas foram conferidas contra as linhas raw, e os 101
arquivos de entrada conservaram hashes e timestamps. Skip, force, `--all` e
mudança de parâmetro foram conferidos nos dados reais, com FastF1, rede e cache
bloqueados durante a execução. Não foram criados testes automatizados.

Os eventos e suas posições originais estão preparados para estudar regiões de
curvas usando `circuit.parquet` e a trajetória X/Y. Essa associação ainda não
foi implementada: o marcador da curva não define seus limites nem o início da
frenagem, e escolher apenas o marcador mais próximo pode ser insuficiente.

## Eventos de acelerador e controle dos pedais — Etapa 4.2

O processamento usa exclusivamente a seleção `IsPushLap` vigente e os Parquets
raw locais. Reutiliza a validação temporal e o matcher de posições das etapas
anteriores. Não importa FastF1, não acessa rede/cache e não modifica raw,
manifesto, qualifying processed, `braking_events.parquet` ou seu `processing.json`.

```powershell
python scripts/process_throttle_events.py --season 2026 --round 13
python scripts/process_throttle_events.py --season 2026 --round 13 --force
python scripts/process_throttle_events.py --season 2026 --all
```

`--all` descobre rounds com qualifying processed local; `--project-root` escolhe
outra raiz. Sem ativar a venv, use `.venv\Scripts\python.exe` no lugar de `python`.
A CLI retorna 0 para sucesso, 1 para resultado parcial/falha e 2 para argumentos
inválidos. Um resultado parcial pode ter Parquet e JSON gravados normalmente;
consulte `status`, `laps`, `session_quality` e `position_quality` no JSON.

### Configuração e agrupamento

Todos os pilotos recebem os mesmos parâmetros. Os defaults são critérios
operacionais iniciais, sujeitos a análise de sensibilidade, não limiares
universais de técnica de pilotagem.

| Opção CLI | Default | Regra |
| --- | ---: | --- |
| `--near-zero-throttle` | 2% | Próximo de zero: throttle ≤ 2 |
| `--full-throttle` | 95% | Full throttle observado: throttle ≥ 95 |
| `--minimum-reduction` | 10 pp | Queda acumulada mínima desde o máximo observado |
| `--minimum-reapplication` | 10 pp | Subida acumulada mínima desde o mínimo observado |
| `--overlap-throttle` | 10% | Overlap operacional: throttle estritamente > 10 |
| `--max-gap-seconds` | 1 s | Gap acima disso interrompe a sequência |

Os 2% preservam a distinção entre residual e acelerador parcial; 95% inclui
retornos observados a 99%, sem exigir exatamente 100%. As amplitudes de 10 pp
evitam transformar toda pequena oscilação em evento. O limite de overlap de
10% separa uma faixa operacional dos valores baixos, sem excluir nenhum overlap
positivo. O gap de 1 s mantém a convenção temporal já usada no projeto.

Somente throttle numérico, finito e entre 0 e 100 é válido. Não há clipping,
conversão de strings, preenchimento, smoothing ou interpolação. Ausência/valor
inválido e gaps quebram sequências. Brake desconhecido quebra overlap/coasting,
mas não impede detectar movimentos válidos do acelerador. Nenhum stream é
ordenado ou deduplicado para corrigir problemas de entrada.

`throttle_reduction` e `throttle_recovery` são movimentos **retrospectivos**,
independentes de Brake. O detector acompanha extremos e exige a amplitude
configurada para confirmar uma direção ou sua reversão. Extremos empatados
usam a última amostra; patamares e pequenas reversões ficam no mesmo movimento.
Uma queda relevante termina a recuperação parcial e inicia outra redução;
uma subida relevante termina a redução e inicia outra recuperação. Reduções
não precisam atingir zero. O agrupamento descreve amplitudes observadas, não
uma trajetória necessariamente monotônica ou um comando contínuo do piloto.

O início fica entre o extremo de referência e a primeira amostra posterior.
`DetectionConfirmedCarRawRowIndex` identifica a amostra posterior que confirmou
a amplitude. Portanto, o início retrospectivo não representa uma detecção
disponível em tempo real. Se o extremo for a primeira amostra de um bloco e
já estiver em throttle parcial, o início é desconhecido: a mudança pode ter
começado antes dos dados disponíveis. Nessa borda, somente sair de 0 numa
subida ou de 100 numa descida permite delimitar o início pela faixa válida.

Na recuperação, `RecoveryExtent` distingue `partial` e `full_throttle`;
`RecoveryOutcome` distingue `interrupted`, `full_throttle` e `incomplete`.
Uma reaplicação pode ser simultaneamente parcial e interrompida. `incomplete`
no outcome significa fim desconhecido por interrupção dos dados; `EventStatus`
também considera início desconhecido. O fim de uma redução ou recuperação
interrompida é delimitado pelo último extremo e a primeira amostra da reversão
que será confirmada retrospectivamente. Gaps não são atravessados para ligar
uma retomada a um retorno distante ao full throttle.

### Full throttle e TimeToFullThrottle

A recuperação que chega a full termina no primeiro cruzamento ascendente de
95%. Nesse caso, `EventEndEarliest/Latest*` são exatamente os limites possíveis
do retorno; não há colunas redundantes para o mesmo intervalo. Cada cruzamento
observável é preservado. Se não houver reaplicação relevante delimitável, seu
início fica nulo e a limitação é `reapplication_not_delimited`.

`FullThrottleSampleCount` conta observações consecutivas acima do threshold a
partir do cruzamento, podendo incluir amostras posteriores ao corpo do evento.
`FullThrottleStatus=confirmed_samples` significa pelo menos duas observações;
`isolated` significa uma observação seguida de valor abaixo do limite;
`unconfirmed_boundary` significa uma observação antes de dados indisponíveis.
`not_reached` identifica recuperações sem retorno. Mesmo a confirmação por
amostras não comprova controle contínuo entre elas. Uma amplitude confirmada
somente depois do primeiro cruzamento recebe a limitação explícita
`amplitude_confirmed_after_full_crossing`.

Quando início e retorno pertencem à mesma recuperação, ambos têm limites
observados e não atravessam dados inválidos/gaps relevantes:

```text
TimeToFullThrottleMinSeconds = max(0, EventEndEarliest - EventStartLatest)
TimeToFullThrottleMaxSeconds = EventEndLatest - EventStartEarliest
```

São limites derivados das observações, não duração exata nem intervalo de
confiança estatístico. Sem início ou retorno delimitado, ambos ficam nulos.
Um início desconhecido permanece nulo mesmo quando o retorno é observado.
Um menor TimeToFullThrottle não implica necessariamente uma saída de curva melhor.

### Overlap, coasting e relação com os eventos de freio

`brake_throttle_overlap` agrupa amostras consecutivas com Brake True e throttle
válido > 0, inclusive 1–2%. `OverlapSampleCount`, mínimo, máximo, mediana, média
e maior gap descrevem somente essas observações; a média não é ponderada pelo
tempo. Contagens e maiores sequências consecutivas acima do limite operacional
e do full throttle permitem distinguir um valor alto isolado dentro de uma
sequência predominantemente baixa. O máximo não representa automaticamente
seu comportamento predominante. Residual, ruído e características do sinal são
explicações possíveis; a observação não prova intenção de usar ambos os pedais.

`coasting` agrupa candidatos observados com Brake False e throttle ≤ 2%.
Brake True nunca é coasting. Para ambos os tipos, início/fim são os pares
consecutivos que entram/saem da condição; limites ausentes ficam nulos.
Um único ponto é preservado com `single_sample`. Os tipos mantêm identidades
independentes: uma redução pode coincidir com coasting ou overlap. Não se impõe
um evento por curva, por frenagem ou por trecho de uma chicane.

O vínculo opcional `RelatedBrakeEventNumber` exige identidade da volta,
relógio validado comum e um único intervalo de freio que contenha temporalmente
as observações de overlap. Vários overlaps podem apontar para a mesma frenagem.
Numeração coincidente não cria vínculo. Interseção parcial, ambiguidade,
ausência de correspondência e braking desatualizado ficam registrados em
`BrakingAssociationStatus`; o acelerador ainda pode ser processado. Hashes e
versões da proveniência de freio são conferidos antes de usar suas referências.

### Schema e arquivos persistidos

Cada sessão mantém estes arquivos, sem divisão por piloto ou tipo de evento:

```text
data/processed/events/season=YYYY/round=RR/Q/
    braking_events.parquet       # Etapa 4.1, schema 2, algoritmo 3 (detecção preservada)
    processing.json              # proveniência de freio
    throttle_events.parquet      # Etapa 4.2, schema 1, algoritmo 2
    throttle_processing.json     # proveniência e auditoria próprias
```

O schema Arrow explícito tem **58 colunas**, inclusive em saídas vazias:

| Grupo | Campos |
| --- | --- |
| Identidade | `Season`, `Round`, `Session`, `Driver`, `DriverNumber`, `LapNumber`, `QualifyingSegment`, `EventNumber`, `EventType` |
| Qualidade | `TimeReference`, `EventStatus`, `EventLimitations` |
| Rastreabilidade car | `FirstObservedCarRawRowIndex`, `LastObservedCarRawRowIndex`, `DetectionConfirmedCarRawRowIndex`, `CarSampleCount` |
| Valores do pedal | `ThrottleStartPercent`, `ThrottleEndPercent`, `ThrottleMinPercent`, `ThrottleMaxPercent`, `ThrottleChangePercentPoints` |
| Recuperação | `RecoveryOutcome`, `RecoveryExtent`, `FullThrottleStatus`, `FullThrottleSampleCount`, `TimeToFullThrottleMinSeconds`, `TimeToFullThrottleMaxSeconds` |
| Limites temporais | `EventStart`/`EventEnd` + `Earliest`/`Latest` + `SessionTimeSeconds`/`LapTimeSeconds` (8 campos) |
| Duração e gaps | `EventDurationMinSeconds`, `EventDurationMaxSeconds`, `EventStartCarSampleGapMs`, `EventEndCarSampleGapMs`, `MaxCarSampleGapMs` |
| Overlap | `OverlapSampleCount`, `OverlapThrottleMinPercent`, `OverlapThrottleMaxPercent`, `OverlapThrottleMedianPercent`, `OverlapThrottleMeanPercent`, `OverlapMaxCarSampleGapMs` |
| Faixas do overlap | `OverlapOperationalSampleCount`, `OverlapOperationalMaxConsecutiveSamples`, `OverlapFullThrottleSampleCount`, `OverlapFullThrottleMaxConsecutiveSamples` |
| Vínculo com freio | `RelatedBrakeEventNumber`, `BrakingAssociationStatus` |
| Posições | `EventStartPositions`, `EventEndPositions`, respectivos `PositionWindowStatus` e `PositionWindowMaxGapMs` (6 campos) |

Índices são zero-based no Parquet raw, antes de separar car/pos. A numeração é
própria dos eventos de throttle em cada volta e não identifica curvas.
Nos movimentos com início delimitado, `ThrottleStartPercent` é o valor anterior
à mudança; mínimo/máximo e contagem usam o corpo entre First/LastObserved,
sem essa âncora. Com início parcial desconhecido, a primeira amostra disponível
entra no corpo. `ThrottleChangePercentPoints` é assinado: mínimo − início
na redução, máximo − início na recuperação; fica nulo nos tipos condicionais.
Os gaps internos excluem as transições e ficam nulos quando só existe uma
amostra no corpo. Campos não aplicáveis ao tipo de evento ficam nulos.

`EventStatus=complete` exige ambos os limites; qualidade espacial e observação
isolada são registradas separadamente. As janelas usam o mesmo `list<struct>`
da Etapa 4.1: `Role`, `RawRowIndex`, `SessionTimeSeconds`, `LapTimeSeconds`,
`X`, `Y`, `Z`, `DeltaFromPreviousMs`, `Status`. Preservam a última posição
estritamente before, todas inside e a primeira estritamente after, inclusive
coincidências nos limites como inside. Não há JSON codificado na célula,
posição representativa, Distance integrado ou timestamp artificial.
Lista nula distingue transição/relógio indeterminável de lista vazia por falta
de pos. Os mesmos status de cobertura/gaps da Etapa 4.1 permanecem disponíveis.

O JSON registra parâmetros, versões, hashes da seleção/raw e dos dois arquivos
de freio, qualidade por volta, totais por piloto/sessão e cobertura das janelas.
Percentuais de overlap usam como denominador todas as amostras válidas com
Brake True e throttle > 0. Não existe score arbitrário de qualidade.
Skip exige fingerprint compatível e hash do Parquet íntegro; mudanças nas
entradas, parâmetros ou versões invalidam a saída. `--force` regrava apenas
os dois arquivos de throttle, cada um por substituição atômica, Parquet primeiro.

### Conferência manual persistida: Monza 2026, round 13, Q

Em 2026-11-09 foram processadas **96 push laps de 22 pilotos**, gerando **2.356
eventos**, 2.294 completos e 62 incompletos. Os dados persistidos têm schema 1
de throttle; o schema 2 dos 675 braking events permanece intacto.

| Piloto | Reduções | Recuperações | Overlaps | Coasting |
| --- | ---: | ---: | ---: | ---: |
| ALB | 7 | 7 | 2 | 4 |
| ALO | 18 | 17 | 6 | 13 |
| ANT | 32 | 33 | 12 | 9 |
| BEA | 45 | 45 | 36 | 21 |
| BOR | 36 | 36 | 23 | 13 |
| BOT | 22 | 22 | 12 | 19 |
| COL | 41 | 43 | 23 | 12 |
| GAS | 48 | 54 | 21 | 26 |
| HAM | 41 | 42 | 37 | 7 |
| HUL | 34 | 35 | 24 | 17 |
| LAW | 42 | 43 | 12 | 36 |
| LEC | 49 | 53 | 42 | 4 |
| LIN | 44 | 44 | 20 | 15 |
| NOR | 46 | 46 | 7 | 40 |
| OCO | 39 | 40 | 33 | 19 |
| PER | 25 | 25 | 20 | 13 |
| PIA | 40 | 41 | 10 | 34 |
| RUS | 44 | 44 | 21 | 25 |
| SAI | 36 | 39 | 20 | 22 |
| STR | 17 | 18 | 17 | 10 |
| TSU | 15 | 15 | 7 | 6 |
| VER | 42 | 42 | 14 | 25 |
| **Total** | **763** | **784** | **419** | **390** |

As contagens são descritivas da seleção, com números de voltas diferentes por
piloto. Não são uma classificação de estilos ou desempenho. Das recuperações,
614 têm retorno observado a full, 163 foram interrompidas e 7 perderam o fim
por dados indisponíveis. Há 30 recuperações com algum limite desconhecido.
TimeToFullThrottle está disponível em **591**: 14 retornos têm início parcial
desconhecido e outros 9 não têm reaplicação relevante delimitada. Há 577 retornos
com múltiplas observações full e 37 isolados. Quatro movimentos confirmam a
amplitude após o primeiro cruzamento, com flag e índice explícitos.

Na sessão, 736 amostras têm overlap positivo; 308 excedem 10%. As faixas
(0,2], (2,10], (10,95) e [95,100] contêm, respectivamente,
151/277/212/96 amostras, ou 20,52%/37,64%/28,80%/13,04%. Todos os 419 episódios
foram associados a uma frenagem por identidade e intervalo temporal.

**LEC, volta 17:** 8 reduções, 8 recuperações, 7 overlaps e nenhum candidato
a coasting. Entre 8,735 e 11,495 s há 12 observações de overlap: dez de 1% e duas
de 2%, média 1,167%, mediana 1%, nenhuma > 10%. Entre 28,575 e 30,496 s, os
valores são `[23, 8, 8, 7, 7, 7, 6, 6, 7]`. Outro episódio contém
`[100, 11, 14, 16]` em 42,855/43,136/43,336/43,496 s: mediana 15%, média 35,25%,
apenas uma observação full durante o overlap. O 100% sucede uma observação
também alta sem freio; isso não basta para classificá-lo como ruído ou técnica
deliberada. Os trechos de 56,336–57,456 s e 71,855–72,535 s preservam
`[68, 10, 10, 11, 12, 14]` e `[8, 9, 11, 18]`.

**HAM, volta 14:** também 8 reduções, 8 recuperações, 7 overlaps e nenhum
candidato a coasting. Em 8,693 s há uma observação isolada de 99% com freio;
em 28,094/28,294 s, `[99, 92]`; em 56,093–57,253 s,
`[99, 2, 2, 1, 3, 5]`. Outras sequências preservam `[4, 5]`, `[23, 17, 18]`,
`[26, 3, 4]` e `[32, 2, 3, 6, 8]`. Essas voltas têm, respectivamente,
37 amostras positivas de overlap para LEC e 22 para HAM, mas apenas 13 e 9
acima de 10%. As contagens descrevem essas observações; frequência variável
impede tratá-las diretamente como tempos de uso simultâneo dos pedais.

Exemplos de reaplicação, com tempos relativos à volta:

| Piloto/volta/evento | Início possível (s) | Retorno a full (s) | TimeToFull mín.–máx. (s) | Gaps início/fim/máx. interno |
| --- | --- | --- | --- | --- |
| LEC / 17 / 5 | [12,575; 12,895] | [15,095; 15,375] | [2,200; 2,800] | 320 / 280 / 480 ms |
| HAM / 14 / 6 | [12,373; 12,693] | [14,814; 15,094] | [2,121; 2,721] | 320 / 280 / 440 ms |

Ambos são completos, com `FullThrottleStatus=confirmed_samples`. Em HAM,
a subida inicial 4→5% integra retrospectivamente a retomada confirmada
posteriormente. A recuperação parcial 16→80% é interrompida; a redução
seguinte 80→61%, em 38,813–39,533 s, ocorre com Brake False e é preservada,
seguida de outra retomada 61→99%. Em LEC, a redução 73→55% também ocorre sem
freio. Isso permite estudar modulações de uma futura região de chicane sem
atribuir agora T1/T2 ou forçar uma única retomada.

A qualidade registra 29.783 amostras car e 30.688 pos. Existem **293 leituras
de 104%**, fora da faixa adotada, e nenhuma ausência/tipo inválido de throttle.
Elas permanecem no raw, interrompem os episódios e não viram 100%. Há 65 gaps
car > 1 s; SessionTime foi validado em todas as voltas. HAM14/LEC17 têm mediana
car de 240 ms e máximo de 960 ms. Há 685 eventos com apenas uma amostra no
corpo; isso inclui diferentes tipos e não prova duração nula do fenômeno.

Das 4.712 janelas possíveis, 4.650 são observáveis: 4.636 `covered` e 14
`covered;data_gap`; 62 são nulas por transição desconhecida e nenhuma é vazia.
Há 4.053 janelas com inside e 14.572 referências a posições reais. Mediana dos
máximos de gap: 321 ms; maior gap: 1.319 ms. São 73 eventos com alguma limitação
de janela, incluindo os inícios/fins não observados. Cobertura por vizinhas
não elimina a incerteza espacial. As 96 voltas têm algum aviso e o status
agregado é `partial`, com código CLI 1 e arquivos efetivamente gravados.

A conferência direta validou corpos dos episódios, transições, fórmula dos
591 TimeToFullThrottle, janelas e suas 14.572 referências no raw, sem
discrepâncias. Todas as condições positivas de overlap/coasting e os 614
cruzamentos full observáveis foram preservados. O roundtrip Pandas → Arrow
preservou schema e valores aninhados. Os 675 braking events foram recalculados
somente em memória para conferir o matcher compartilhado, sem diferenças.
Hashes e mtimes dos **103 arquivos protegidos** (raw, manifesto, seleção e
as duas saídas de freio) permaneceram iguais.

Repetição e `--all` confirmaram skip; `--force` reproduziu os mesmos bytes do
Parquet. Alterar `--minimum-reapplication` para 12 pp invalidou a saída e
gerou 2.346 eventos; restaurar 10 pp recuperou os 2.356 eventos originais.
As execuções foram locais, com bloqueio de rede, importação de FastF1 e acesso
ao cache. Ruff passou nos arquivos alterados. Não foram criados testes
automatizados ou scripts de smoke test. Brake desconhecido, ausência de
throttle, fallback de relógio e vínculo com braking desatualizado não ocorreram
nesta sessão; seu tratamento foi revisado em código, sem validação empírica aqui.

Os eventos de freio e acelerador têm identidade, limites temporais e janelas
originais preparados para a associação geométrica da Etapa 5. Isso não garante
cobertura de todo evento. Regiões de curvas, ápice, distâncias, features,
clustering, predição e dashboard continuam fora desta implementação.

## Notebook de inspeção: Leclerc, volta 17

O [notebook de velocidade e curvas](notebooks/monza_2026/lec_volta17_velocidade_curvas.ipynb)
mostra a volta 17 do Leclerc em Monza 2026, round 13, Q/Q3, com a trajetória
colorida pela velocidade e os 11 marcadores T1–T11 do `circuit.parquet`.
Foi executado e contém o gráfico e as tabelas incorporados à saída.

Para executar novamente no VS Code:

1. Instale o suporte opcional na raiz: `python -m pip install -e ".[notebooks]"`.
2. Abra o notebook e selecione o interpretador `.venv\Scripts\python.exe` como kernel.
3. Execute todas as células em ordem. Parâmetros e caminhos estão na primeira célula de código.

O notebook lê somente os Parquets locais. Como Speed está em car e X/Y em pos,
a cor usa a velocidade observada mais próxima no relógio validado, com limite
de 150 ms. Essa associação existe apenas em memória para visualização:
não é medição simultânea, não interpola canais e não altera os detectores de
eventos. Cada segmento recebe a velocidade associada à sua posição inicial;
sem correspondência, fica cinza. Gaps pos > 1 s não são ligados.

As curvas usam diretamente suas coordenadas X/Y, sem associação à trajetória
ou dependência de Distance, que está nula nos 11 marcadores atuais. A rotação
visual de 90° é aplicada igualmente à trajetória e às curvas; pode ser zerada.
Os marcadores não representam ápices detectados ou limites de regiões de curva.

Na execução manual de 2026-11-10: 307 amostras car, 311 pos, 286 posições com
velocidade associada (delta mediano 59 ms; máximo 140 ms), 285 segmentos
coloridos e 25 cinza. Os 105 arquivos existentes em raw/processed mantiveram
hashes e mtimes. O notebook inclui uma instrução opcional para exportar PNG;
nenhum novo Parquet foi gravado. Ruff passou no notebook.

O mesmo notebook contém a conferência da **T1 para LEC17 e HAM14**. O recorte
manual de 9,0–12,5 s escolhe o primeiro vale local; não define uma região de curva.
A janela do mínimo vai da amostra car anterior à posterior, ambas com velocidade
maior. Todas as posições dentro dela e as vizinhas externas estão identificadas
em tabelas e em gráficos temporal/espacial, sem usar o nearest do mapa de cores.

| Caso | Mínimo observado | Janela entre vizinhas | Distância das posições inside à T1 |
| --- | --- | --- | --- |
| LEC17 | 83 km/h em 11,935 s | 11,775–12,135 s | 24,38–31,47 m (3 posições) |
| HAM14 | 80 km/h em 12,013 s | 11,773–12,373 s | 31,47–35,82 m (2 posições) |

O marcador T1 está em X=−569,580505 e Y=8153,724609, nas unidades raw (1/10 m).
Mesmo incluindo como contexto as posições imediatamente antes/depois das janelas,
a menor distância amostrada é 20,50 m para LEC e 22,53 m para HAM. A posição mais
próxima do marcador na volta ocorre antes: LEC em 10,596 s (1,79 m) e HAM em
10,673 s (0,63 m). Nesses dois exemplos, o primeiro mínimo local observado não
coincide com o marcador. As distâncias são de pontos observados, não limites de
todas as posições físicas possíveis entre amostras. A janela pressupõe o vale
local observado; não estima exatamente o mínimo físico. Marcadores manuais não
garantem a posição do mínimo de velocidade, e esses casos não permitem generalizar
para todas as voltas ou curvas. Resultados em memória, preservados como saídas do
notebook; os 105 arquivos raw/processed continuaram intactos.

## Brasil 2026 / Norris: inspeção visual executada

O [notebook de Norris](notebooks/brasil_2026/norris_brasil_2026_velocidade_curvas.ipynb)
contém o mapa de velocidade, os 15 marcadores e a inspeção da T1 de São Paulo
2026, round 20, Q. Foi executado em 2026-11-10, com tabelas e duas figuras salvas
nas saídas das células. Os dados e o notebook anteriores de Monza foram preservados.

Após uma primeira tentativa com HTTP 401, o FastF1 foi atualizado para 3.9.2
e a autenticação foi configurada. A exigência de F1 TV Access ou superior está na
[nota oficial da versão 3.9.0](https://github.com/theOehrly/Fast-F1/releases/tag/v3.9.0).
A coleta autenticada terminou com sucesso: **391 voltas**, metadados de Q1/Q2/Q3,
circuito com Distance em **15/15 curvas** e **24 Parquets de telemetria de NOR**.
O processamento gravou as 391 linhas com flags em `data/processed/laps`.

```powershell
.venv\Scripts\python.exe scripts/authenticate_f1.py
.venv\Scripts\python.exe scripts/collect_data.py --season 2026 --round 20 --session Q --telemetry --drivers NOR
.venv\Scripts\python.exe scripts/process_qualifying.py --season 2026 --round 20
```

**A sessão foi molhada:** as 391 voltas receberam `TrackCondition=WET`; há
141 com validade básica, mas zero `IsValidForAnalysis` e zero `IsPushLap`, pois
os critérios atuais exigem pista seca. Exclusivamente para este teste visual,
o notebook seleciona a menor LapTime de Norris entre `IsBasicValid=True`, com
desempate por LapNumber: **volta 23, Q3, 1:27.470, INTERMEDIATE**. Sua exclusão
`wet_track` permanece no processed; os critérios científicos não foram alterados.

O mapa usa 330 amostras car e 334 pos; 305 posições recebem uma velocidade a
até 150 ms (delta mediano 51 ms). São 303 segmentos coloridos e 29 cinza; um
segmento com gap pos de 1,06 s não é desenhado. A rotação de 90° é apenas visual
e afeta igualmente trajetória e marcadores. Distance não participa da análise.

Na T1, o recorte manual 4–8 s isola o mínimo local de **81 km/h em 7,212 s**.
As velocidades vizinhas são 82 km/h em 7,052 s e 83 km/h em 7,492 s: janela de
440 ms. Suas duas posições inside estão a **10,79 e 15,32 m** do marcador.
Mesmo incluindo as vizinhas externas, a menor distância amostrada é 6,79 m.
A posição mais próxima de T1 ocorre antes, em 6,702 s, a 1,75 m. Nesse exemplo,
as posições observadas na janela do mínimo não coincidem com o marcador; a
amostragem não determina todas as posições contínuas ou o mínimo físico exato.

As sete células de código executaram com FastF1/rede externa e escrita nos dados
bloqueados; figuras inspecionadas e Ruff aprovado. Associações e tabelas existem
em memória e nas saídas do notebook. Não foram criados Parquets de eventos ou de
telemetria processada para o Brasil.

## Mapeamento de marcadores nas push laps — Etapa 5.1

`processing/corner_mapping/` consome somente `IsPushLap=True` da seleção local,
o circuito e as telemetrias correspondentes. Reutiliza seleção, identidade,
validação temporal, estrutura de posições, paths, logging e escrita atômica.
Analisa exclusivamente `DataStream=pos`, sem depender do fluxo car. Não importa
FastF1, consulta rede/cache ou altera raw, qualifying laps e eventos existentes.

```powershell
.venv\Scripts\python.exe scripts/map_corner_anchors.py --season 2026 --round 13
.venv\Scripts\python.exe scripts/map_corner_anchors.py --season 2026 --round 13 --force
.venv\Scripts\python.exe scripts/map_corner_anchors.py --season 2026 --all
```

Saídas: `data/processed/corner_mapping/season=YYYY/round=RR/Q/` com
`corner_anchors.parquet` e `processing.json`. `--all` descobre somente processed
local; `--project-root` e `F1_ANALYSIS_ROOT` seguem o padrão existente. Retornos:
0 para execução bem-sucedida/skip, mesmo com limitações de qualidade; 1 para
falhas reais de entrada/processamento/escrita; 2 para argumentos inválidos.

### Trajetória, candidatos e ordem

O índice é a posição da linha no Parquet raw completo. A ordem original de pos
é preservada. A auditoria contabiliza SessionTime/Time/Date, coordenadas,
Status, ausências, duplicatas, retrocessos, gaps e amostras excluídas.
SessionTime é canônico; não há fallback de relógio nesta etapa. A busca aceita
X/Y numéricos finitos, SessionTime/Time conhecidos e não duplicados e Status
exatamente OnTrack. Todas as ocorrências de timestamps duplicados são excluídas
da busca. Retrocesso de SessionTime ou contradição entre origens dos relógios
inviabiliza a volta; nenhum timestamp é corrigido. Date é conferido quando
disponível; ausência de Date não impede usar SessionTime/Time coerentes.
As vizinhas continuam sendo as imediatamente adjacentes no pos original,
inclusive observações inválidas, que recebem limitações explícitas.

Marcadores são ordenados por Number crescente e Letter lexicográfica, com
sufixo vazio primeiro. A ordem nominal é conferida contra a trajetória;
marcadores inválidos/duplicados permanecem como linhas inconclusivas identificadas
pelo índice original. Não se infere uma ordem usando Angle ou Distance.

A distância é `hypot(pos.X - marker.X, pos.Y - marker.Y) / 10`, em metros.
A escala foi conferida nos docstrings `core.Telemetry` e `_api.position_data`
do FastF1 3.9.2: décimos de metro desde 2020. A CLI recusa temporadas anteriores,
cuja escala não foi validada nesta etapa. Distance nulo não impede o mapeamento.

Para cada marcador, são retidas até K observações mais próximas dentro de uma
faixa relativa à menor distância. Programação dinâmica procura a combinação
com maior cobertura de marcadores e, em seguida, menor soma de distâncias,
respeitando índices/timestamps **não decrescentes**. Empates de custo são
resolvidos deterministicamente pela sequência de índices dos candidatos.
Não há penalidade artificial em metros para pular um marcador; conflitos sem
solução mantêm a linha sem âncora. A busca não expande os candidatos para impor
uma correspondência distante. Índices iguais são permitidos e marcados como
ambíguos quando compartilhados por curvas.

| Parâmetro CLI | Padrão | Significado operacional |
| --- | ---: | --- |
| `--candidate-count` | 5 | Máximo de candidatos por marcador |
| `--candidate-band-meters` | 10 | Candidato até menor distância + 10 m |
| `--ambiguity-delta-meters` | 2 | Aumento máximo da soma de distâncias de uma alternativa ordenada com a mesma cobertura ótima |
| `--distance-warning-meters` | 25 | Âncora mais distante recebe aviso e status ambiguous; não é descartada |
| `--max-gap-seconds` | 1 | Aviso de gap temporal, inclusive perto da âncora |

Todos são positivos, explícitos e independentes de piloto. Não são limites de
erro físico nem scores de confiança. A ambiguidade usa o custo de caminhos
ordenados alternativos, calculado por passagens forward/backward. Não basta a
distância isolada do segundo ponto. A escolha principal é preservada mesmo
quando há alternativas plausíveis; o limite de K é registrado quando truncou
a faixa. As conclusões são condicionais ao conjunto de candidatos.

### Schema e estados

Schema Arrow explícito versão 1, 27 colunas, incluindo listas de structs nativas.
Mantém uma linha por marcador e linha selecionada, inclusive para entradas
insuficientes. `SelectionRow` permite auditar inclusive seleções rejeitadas;
identidades inválidas não são inventadas para preencher campos ausentes.

| Colunas | Conteúdo |
| --- | --- |
| Season, Round, Session, Driver, DriverNumber, LapNumber, QualifyingSegment | Identidade consumida da seleção, conferida no raw |
| SelectionRow, MarkerRowIndex | Índices posicionais originais da seleção/circuito |
| CornerOrder, CornerNumber, CornerLetter, MarkerX, MarkerY | Ordem nominal e identificadores/coordenadas do marcador |
| PositionRawRowIndex, PositionSessionTimeSeconds, PositionLapTimeSeconds, MarkerDistanceMeters | Âncora principal e distância euclidiana observada |
| UnconstrainedPositionRawRowIndex, UnconstrainedMarkerDistanceMeters | Melhor candidata geométrica independente, para comparação de ordem |
| CandidateCount, PlausibleCandidateCount, CandidatePositions | Candidatos e seus índices, tempos, distâncias e aumento de custo ordenado |
| AnchorPositions, AnchorMaxGapMs | Amostras before/anchor/after e maior gap local |
| MappingStatus, MappingLimitations | Estado e lista de limitações interpretáveis |

`CandidatePositions.OrderedCostIncreaseMeters=null` indica que o candidato não
participa de uma combinação com a cobertura máxima encontrada. Valores até a
margem de ambiguidade são plausíveis sob o critério operacional. As listas
`AnchorPositions` reutilizam o struct de posições anterior e acrescentam Date
original em ISO: Role, RawRowIndex, SessionTimeSeconds, LapTimeSeconds, X/Y/Z,
Status, DeltaFromPreviousMs e Date. O primeiro delta é nulo; os demais referem-se
à amostra anterior da lista. Campos de âncora e lista ficam nulos sem associação.

- `mapped`: âncora ordenada sem alternativas próximas ou limitações locais que
  exijam ambiguidade. Ainda pode haver distância relevante abaixo do aviso.
- `ambiguous`: múltiplas alternativas ordenadas, amostra compartilhada, distância
  acima do aviso, gap grande ou vizinhança incompleta/inválida. A âncora escolhida
  continua disponível para inspeção, sem promessa de alta precisão.
- `unmapped`: existem observações elegíveis, mas o marcador ficou sem associação
  na combinação ordenada; o motivo é preservado.
- `insufficient_data`: marcador inválido ou falta de trajetória utilizável,
  incluindo falhas de entrada/identidade registradas na auditoria.

### Proveniência e idempotência

`processing.json` guarda versões de algoritmo/schema, hashes da seleção,
circuito, telemetrias examinadas, módulos usados, versões de bibliotecas,
parâmetros, hash da saída, auditoria por volta, exclusões/gaps e resumo de qualidade
por curva/piloto. Qualidade e falha de execução são conceitos separados.
Entradas/parâmetros/implementação inalterados e hash da saída conferido fazem
skip sem regravar o produto ou a auditoria. Mudanças invalidam automaticamente;
`--force` regrava. Resultados com falhas de execução são tentados novamente.
Cada arquivo é substituído atomicamente; não há transação entre os dois. Se
houver interrupção entre escritas, os hashes impedem reutilização incoerente.
Use um escritor por partição.

Conferência real: skip preservou hashes/mtimes; force reproduziu os mesmos
registros e regravou o arquivo; alterar a margem de ambiguidade de 2 para 3 m
invalidou a saída e mudou os ambíguos de 232 para 336. Os padrões foram restaurados.
`--all` processou Monza e produziu um dataset vazio, com schema completo, para
São Paulo/round 20, que possui zero push laps pelo critério vigente de pista seca.

### Validação real de Monza 2026, round 13, Q

96 push laps de 22 pilotos × 11 marcadores = **1.056 linhas persistidas**:
**824 mapped, 232 ambiguous, zero unmapped e zero insufficient_data**. Todas
têm uma âncora escolhida, incluindo as ambíguas. Nenhuma inversão temporal;
um empate, envolvendo duas linhas que compartilham uma amostra.

| Caso | Curva | RawRowIndex | Tempo de volta (s) | Distância (m) | Status |
| --- | --- | ---: | ---: | ---: | --- |
| LEC17 | T1 | 76 | 10,596 | 1,791 | ambiguous |
| LEC17 | T2 | 97 | 13,075 | 1,664 | ambiguous |
| HAM14 | T1 | 83 | 10,673 | 0,627 | mapped |
| HAM14 | T2 | 102 | 13,233 | 2,603 | mapped |

As referências da T1 foram reproduzidas sem hardcode. Para LEC17/T1, outra
observação em 10,856 s fica a 1,903 m e aumenta o custo ordenado em apenas
0,111 m: a escolha principal coincide com a anterior, mas é ambígua.

| Curva | Mediana (m) | p95 (m) | Máximo (m) |
| --- | ---: | ---: | ---: |
| T1 | 1,599 | 3,627 | 8,961 |
| T2 | 1,457 | 3,901 | 9,850 |
| T3 | 4,753 | 15,869 | 18,400 |
| T4 | 1,985 | 6,467 | 9,596 |
| T5 | 2,341 | 6,808 | 57,689 |
| T6 | 3,480 | 9,183 | 12,094 |
| T7 | 2,635 | 7,585 | 10,187 |
| T8 | 3,009 | 8,796 | 28,374 |
| T9 | 3,585 | 8,443 | 21,670 |
| T10 | 4,683 | 10,875 | 27,285 |
| T11 | 3,973 | 11,022 | 28,405 |

Mediana global 2,667 m e p95 10,029 m. T3 apresenta maior dispersão central;
a média global esconderia os extremos. Há 225 linhas com alternativas plausíveis,
16 com candidatos limitados por K, 9 com gap local > 1 s e 4 acima do aviso de
25 m; as categorias se sobrepõem. Maior gap local: 1.319 ms. Foram auditadas
30.688 amostras pos, sem exclusões; há 50 gaps > 1 s no conjunto dos streams.

SAI2/T4 e T5 compartilham a linha raw 251 em 33,983 s, com distâncias de 7,471 m
e 57,689 m. O raw contém coordenadas repetidas e um salto espacial após a âncora
de 111,63 m em apenas 280 ms. Isso pede revisão do posicionamento, sem concluir que o piloto
cortou a chicane. RUS7/T11, ANT15/T8 e NOR9/T10 combinam distâncias acima de
25 m com gaps locais > 1 s. HAM14/T9 tem 21,670 m e gap de 840 ms, abaixo dos
avisos padrão: `mapped` também exige ler as métricas, não só o status.

### Notebook e convenção de validação

Abra [step_5_1_corner_mapping.ipynb](notebooks/monza_2026/step_5_1_corner_mapping.ipynb)
com o kernel da `.venv` e execute em ordem. Foi executado com os arquivos reais,
contendo integridade/hashes, conferência de cada âncora e vizinhas no raw,
tabelas HAM/LEC, dois mapas completos, zoom T1/T2, ordem de todas as voltas,
boxplot por curva e inspeção de casos problemáticos. Os outputs relevantes
ficam incorporados; não há coleta nem segunda implementação do mapeador.
Foram executadas as 10 células de código, sem erros, com cinco figuras
inspecionadas. Ruff passou. Os 154 arquivos protegidos existentes no início
(raw/manifesto, seleções, eventos, cache e notebooks anteriores) conservaram
hashes e mtimes; durante o notebook, os 137 arquivos raw/processed também ficaram intactos.

A partir desta etapa, **cada nova implementação deve ter notebook próprio de
validação**, associado à etapa, documentado, reexecutável, usando dados reais e
incluindo integridade, resultados, limitações e gráficos pertinentes. Não deve
alterar raw/processed ou substituir a auditoria. A convenção está no AGENTS e
no contexto; não exige notebooks retroativos nem uma suíte automatizada.

Os resultados permitem iniciar o estudo da Etapa 5.2, com revisão dos casos
ambíguos/distantes e dos gaps. Não garantem a localização física exata dos
marcadores nem uma passagem entre as vizinhas. Mínimos de velocidade, ápices,
limites de curva e associação de eventos não foram implementados nesta etapa.

## Etapa 5.2 — mínimos locais de velocidade

Regeneração local, na ordem dos contextos; mudanças de implementação, versões,
entradas e parâmetros invalidam o skip automaticamente, sem precisar de force:

```powershell
python scripts/process_telemetry_events.py --season 2026 --round 13
python scripts/process_throttle_events.py --season 2026 --round 13
python scripts/process_speed_minima.py --season 2026 --round 13
```

A 5.2 também aceita `--all` e `--force`. Consome apenas push laps locais, grava
`data/processed/speed_minima/season=YYYY/round=RR/Q/speed_minima.parquet`
e `processing.json` (algoritmo/schema 1). Não altera raw, seleção ou anchors.

Qualidade compartilhada em `processing/telemetry/car_quality.py`:

- Speed/RPM/nGear constantes em ≥5 amostras e ≥1 s, sem gap >1 s:
  `invalid` somente com freio em velocidade positiva, throttle >100 ou salto
  implausível na saída. Sem evidência, `unconfirmed`; repetição sozinha não prova
  defeito. Pedais não participam da igualdade; XY não participa da regra.
- Aceleração implícita entre amostras consecutivas válidas:
  `(ΔSpeed/3,6)/ΔSessionTime`. Valores >35 ou <−100 m/s² marcam saltos.
- Throttle >100 é inválido por definição. Amostras assim fora dos trechos invalid
  (defeitos curtos demais para a regra de trechos) ficam na auditoria
  `throttle_above_100_samples`.
- Na 5.2, trechos inválidos são excluídos da detecção e separam segmentos
  (`frozen_car_channels`). Saltos separam com `implausible_speed_step`,
  preservando ambas as amostras. Trechos unconfirmed são mantidos; janelas que
  os intersectam recebem `constant_motion_channels`, sem alterar status.

**Etapas 4.1/4.2: detecção idêntica; acrescentada marcação de qualidade.**
Somente `EventLimitations` muda, com tokens separados por ponto e vírgula e
acrescentados ao final. O envelope de marcação usa os limites conhecidos do evento;
quando a borda externa (início mais cedo ou fim mais tarde) é desconhecida, inclui
a amostra car vizinha ao fragmento observado, se não houver gap. Assim, um evento
censurado pelo próprio defeito (ex.: throttle 104 congelado antes do primeiro valor
válido) também é marcado. A ligação temporal da 5.2 continua usando só o envelope
observado.

| Token | Quando | Uso |
| --- | --- | --- |
| `frozen_car_channels` | envelope intersecta trecho invalid | **excluir o evento de métricas** |
| `throttle_above_100` | envelope contém throttle >100 fora dos trechos invalid | **excluir o evento de métricas** |
| `constant_motion_channels` | envelope intersecta trecho unconfirmed | informativo |

Identidades, contagens, limites, durações, status, posições e associações
permanecem iguais. Versões atuais: freio algoritmo 3/schema 2; acelerador
algoritmo 2/schema 1. Parâmetros e hash de `car_quality.py` entram nos
fingerprints. A 5.2 só usa eventos como contexto se os recibos da 4.1/4.2 tiverem
os mesmos parâmetros e o mesmo hash de qualidade car; divergência torna aquele
contexto stale (`null`), sem impedir os vales.

O detector usa apenas Speed original e SessionTime validado. Gaps >1 s,
velocidade inválida e timestamps ausentes também separam segmentos; relógio car
duplicado/invertido impede detecção com auditoria. Um platô interno exige ambas
as vizinhas maiores; na borda, exige a única vizinha maior. Segmento de um único
platô não gera candidato. Proeminência usa os máximos laterais até Speed
estritamente menor ou borda, conservando os três valores e limites de busca.

Padrão **10 km/h**: prominent ≥10, weak abaixo disso, null nas bordas.
`MinimumStatus`: somente complete/incomplete. Bordas são incomplete; vale interno
também fica incomplete quando um lado termina em defeito e sua proeminência
lateral não alcança o limiar (`unconfirmed:lado:motivo`). Início/fim da volta
não impõem essa censura. `prominence_bounded:lado:motivo` distingue lap_edge,
data_gap, frozen_car_channels, implausible_speed_step, invalid_speed e missing_timestamp.

Platôs preservam todos os índices/tempos; janelas usam vizinhas car reais e o
matcher espacial compartilhado. Sem interpolação, suavização, resampling ou Distance.
`PositionLimitations` recebe `repeated_coordinates` quando duas posições
consecutivas da janela repetem X e Y; as posições continuam persistidas, mas o
notebook não as usa para distâncias diagnósticas.
Eventos/anchors são contexto: freio/redução usam [início da janela −3 s; fim do
platô]; recuperação, [início da janela; fim do platô +3 s]; overlap/coasting, a
janela. Todos os IDs compatíveis são preservados. `[]` significa ausência observada;
`null`, contexto indisponível/stale. `partial` é atribuído por vale quando há
fallback de evento ligado ou eventos sem intervalo determinável na volta;
indisponibilidade de fontes mantém a semântica anterior.
Anchors anteriores/posteriores são estritos; os internos têm lista própria.
Anchor em trecho inválido recebe `anchor_during_frozen_car_data:previous|next|within`
no contexto, sem corrigir a 5.1.

CLI da 5.2: `--project-root`, `--min-prominence-kmh` (10), `--max-gap-seconds` (1),
`--context-lookback-seconds` (3), `--context-lookahead-seconds` (3).
Nas três etapas, qualidade configurável por `--freeze-min-samples` (5),
`--freeze-min-seconds` (1), `--max-valid-speed-kmh` (400),
`--max-plausible-acceleration-ms2` (35), `--max-plausible-deceleration-ms2` (100).
**Todos os limiares são critérios operacionais calibrados inicialmente em
Monza 2026, configuráveis e a reavaliar por circuito; não são limites físicos
universais nem certificação da qualidade.**

Verificado em 2026-11-11: 96 voltas, **1.279 candidatos: 550 prominent, 549 weak,
180 sem classe; 1.068 complete e 211 incomplete**. Há 31 internos incomplete,
nenhum prominent. Por volta, prominent+complete: 4 em 2 voltas, 5 em 23,
6 em 70 e 7 em 1. O round 20 tem saída vazia tipada (zero push laps).
19 trechos: 18 invalid, 1 unconfirmed (PIA2); 17 saltos, três fora dos trechos
inválidos (BOR5, ALO2, COL17); 8 amostras de throttle >100 fora dos trechos.
Freio: 675 eventos, 18 com `frozen_car_channels` e 3 com `throttle_above_100`
(COL8, também congelado; BOR5 no início da volta; STR5). Acelerador: 2.356 eventos,
14 com `frozen_car_channels`, dos quais 9 são fragmentos censurados pelo trecho
(GAS 4, COL 2, SAI 3), marcados pela vizinha da borda. Os 419 overlaps mantêm
associação única à frenagem.

**Defeito conhecido:** 15 congelamentos de Alpine/Williams em Roggia. Os anchors
T4/T5 da 5.1 ainda podem estar mapped nesses trechos; auditoria/correção espacial
permanece pendente para 5.1.1. Não comparar pilotos sem informar cobertura útil.

**Pendências conhecidas (sem regra persistida):**

- Freio ligado só com acelerador ≥98%, em amostra isolada e sem desaceleração
  clara: 6 frenagens complete em Monza (LEC5, VER5, SAI8, PIA2 e duas em ALO5)
  seguem sem token. São forte suspeita de defeito, não prova. A métrica de ponto
  de frenagem deve usar a frenagem principal de cada complexo (maior queda de
  velocidade), não o primeiro evento; em ALO5 a amostra isolada precede a
  frenagem real de Roggia em ~1 s.
- Mínimos iguais separados por pico menor que o limiar recebem a mesma
  proeminência, porque a busca só para em valor estritamente menor; um
  quase-empate seria tratado de forma mais restritiva. Único caso em Monza: LIN2
  em Roggia, 113 → 119 → 113, proeminência 190 nos dois. A 5.3 deve agrupá-los.
- A cobertura por região entre anchors não mede cobertura por curva (ver abaixo);
  deve ser refeita por complexo na 5.3.

O [notebook 5.2](notebooks/monza_2026/step_5_2_speed_minima.ipynb) é offline, somente leitura:
audita raw/Parquets, mostra defeitos, eventos marcados por piloto/região e por rota
de marcação, a pendência de freio a pleno acelerador, cobertura entre anchors
consecutivos, quantis dos saltos, sensibilidade 3/5/10/15/20, LEC17/HAM14,
validação cruzada e o empate LIN2. Também confere que 4.1, 4.2 e 5.2 usam o mesmo
hash/parâmetros de qualidade car. Em memória, os 550 prominent+complete têm ciclo
temporal compatível, também sem eventos com tokens de exclusão; 29 ciclos
exploratórios sem esse vale são agrupados em 10 com trecho inválido, 16 com gap e
três toques curtos de freio com acelerador parcial (BEA14, OCO5, OCO8). Isso não
define curvas.

Cobertura (em memória): cada vale complete entra só na região que contém o início
do platô, e o heatmap mostra a fração k/N das push laps. As colunas **não são
curvas**: o vale principal da primeira chicane fica depois do anchor T2 em 59
voltas, antes dele em 20 e atravessa o anchor em 14, dividindo a mesma curva entre
T1→T2 e T2→T3. Zeros em T3→T4 e T9→T10 são regiões sem frenagem. O sinal de perda
por defeito é T4→T5: GAS 2/6, COL 0/6, SAI 1/5, ALB 0/1.

Curva Grande: queda pequena em 95/96 voltas, proeminência 1–8 (mediana 5),
throttle válido 99–100%; 77 complete sem freio na janela expandida, 18 incomplete.
A única janela com freio é SAI8: uma amostra isolada a 100% de acelerador, sem
desaceleração, 0,9 s antes do congelamento (pendência acima). Causa
indeterminada; não caracteriza estilo.
LEC17/HAM14 mantêm dois vales complete na primeira chicane: primeiro weak,
segundo prominent. A diferença de classe não descreve estilo. O residual de
LEC17 não equivale a overlap operacional, mesmo com evento efetivamente persistido.

Mapas mostram todos os complete (weak identificados) e só prominent. Distâncias
são diagnósticas entre XY observados, divididos por 10 para metros, sem ampliar
schema. Platôs não ganham instante fictício; dispersões não são limites físicos.
Censura, cobertura insuficiente ou |Δcar–pos| >150 ms deixam distância nula.
Distância percorrida não é calculada. Notebook executado e figuras inspecionadas.
Futuras comparações entre companheiros devem reportar voltas/regiões utilizáveis
por piloto. Essa validação da 5.2 não delimita regiões; a 5.3A descrita abaixo
acrescenta os grupos operacionais, ainda sem entrada/saída física.

## Validação completa — Austrália 2026, Q

Em 2026-11-11 foi executado o fluxo existente para o round 1, sem alterar
algoritmos ou limiares. Sequência de coleta e seleção:

```powershell
python scripts/collect_data.py --season 2026 --event Australia --session Q
python scripts/process_qualifying.py --season 2026 --round 1
python scripts/collect_push_telemetry.py --season 2026 --round 1
```

A coleta sem telemetria deixou Distance ausente nos 14 marcadores. Depois da
coleta seletiva, o circuito foi completado com os coletores existentes; isso
não grava telemetria adicional fora das push laps:

```python
from f1_analysis.collection.circuit_collector import collect_circuit
from f1_analysis.collection.pipeline import collect_event
from f1_analysis.collection.session_collector import load_session

collect_circuit(load_session(2026, 1, "Q", telemetry=True))
collect_event(2026, 1, "Q")  # skip dos artefatos; atualiza cobertura no manifesto
```

Processamento local e separado da coleta:

```powershell
python scripts/process_telemetry_events.py --season 2026 --round 1
python scripts/process_throttle_events.py --season 2026 --round 1
python scripts/map_corner_anchors.py --season 2026 --round 1
python scripts/process_speed_minima.py --season 2026 --round 1
```

No Windows, use `.venv\Scripts\python.exe` no lugar de `python`.
As CLIs 4.1/4.2 retornaram 1 por status partial de qualidade; os recibos não têm
erros de processamento por volta. Não se usou force.

| Produto persistido | Resultado |
| --- | --- |
| Voltas | 353 preservadas; 163 válidas; 101 push laps de 19 pilotos |
| Telemetria | 101 arquivos, todos com car/pos |
| Circuito | 14 marcadores, Distance completo; ignorado na análise espacial |
| Freio | 698 eventos, 679 complete/19 incomplete |
| Acelerador | 3.154 eventos, incluindo 322 overlaps associados à frenagem |
| Anchors | 1.414: 1.143 mapped/271 ambiguous |
| Mínimos | 1.459: 757 prominent/470 weak/232 sem classe; 1.202 complete/257 incomplete |

Abra os notebooks em ordem para leitura; cada um é reexecutável e independente
dos demais, consumindo apenas os arquivos locais:

1. [Coleta, seleção e streams](notebooks/australia_2026/australia_2026_collection_selection.ipynb).
2. [Etapas 4.1/4.2 — eventos e qualidade](notebooks/australia_2026/australia_2026_step_4_events.ipynb).
3. [Etapa 5.1 — anchors e marcadores](notebooks/australia_2026/australia_2026_step_5_1_corner_mapping.ipynb).
4. [Etapa 5.2 — mínimos, cobertura e distâncias](notebooks/australia_2026/australia_2026_step_5_2_speed_minima.ipynb).

Foram executadas 34 células de código, com 22 figuras inspecionadas. Incluem
conferência de hashes/schemas/índices raw, eventos/posições, casos LEC23/HAM24/NOR25,
mapas, cobertura k/N por piloto/região e sensibilidade de proeminência.
Ruff check/format aprovados. Processamento e notebooks preservaram raw; nova
execução confirmou skip, incluindo coleta sem carregar a sessão novamente.

**Limites encontrados:** um trecho invalid em RUS13 e 28 saltos implausíveis;
gaps em 64 voltas car/60 pos; 19 pares de mínimos iguais separados por subida
pequena; 15 frenagens sem tokens somente a pleno acelerador. Os tokens de exclusão
marcam dois freios/dois overlaps de RUS13 e um freio/um overlap de LAW7.
O FastF1 não forneceu voltas de STR/SAI; VER não tem push lap selecionada.
DRY foi inferido pelos compostos, sem dados de rainfall.

Em memória, 738/757 prominent+complete têm ciclo compatível (97,49%). Entre as
19 exceções, 16 apresentam pleno acelerador observado, duas gap e uma salto.
Há **195 candidatos internos em [8;25) km/h**: a lacuna que motivou o padrão 10
em Monza não se repete em Albert Park. A sensibilidade não recalcula confirmação;
o limiar permanece operacional e precisa de reavaliação por circuito.
Nenhuma dessas contagens define curva, causa física ou estilo de pilotagem.
Distâncias usam apenas XY observados; cobertura, ciclos e distâncias não ampliam
schemas. Nessa validação, os dados anteriores foram preservados e não houve
implementação da 5.1.1 ou da 5.3.

## Etapa 5.3A — complexos operacionais por consenso

Um **complexo operacional** reúne marcadores associados a uma sequência de
intervenções sem retorno sustentado ao acelerador pleno entre elas. A estrutura
é comum à sessão e usa um voto por piloto. Ela não classifica a geometria das
curvas nem determina seus limites físicos. Marcadores normalmente percorridos
sem episódio próprio permanecem como **passagens sem intervenção detectada**.

O processamento usa somente push laps atuais de `load_push_selection` e os
artefatos locais de circuito, telemetria, eventos 4.1/4.2, anchors 5.1 e mínimos
5.2. Não coleta, não acessa FastF1/rede/cache e não executa etapas anteriores.
Verifica hashes, schemas, versões, seleção, dependências e parâmetros/hash de
`car_quality` dos recibos. Fonte ausente ou desatualizada gera limitação e
abstenção; não produz evidência substituta.

### Episódios, correspondência e pleno

Os episódios são montados a partir de `braking` e `throttle_reduction` existentes.
Uma redução começa na primeira amostra abaixo do limiar de pleno: a 4.2 inicia o
evento logo após o máximo, inclusive em quedas como 100 → 99% que mantêm o pleno
por vários segundos. Uma frenagem começa no primeiro `Brake=True` observado, mesmo
com acelerador ainda pleno, pois é a transição física do pedal. O episódio termina
na primeira observação válida de pleno após a intervenção. Eventos auxiliares de
recuperação, coasting e overlap preservam o contexto e os IDs. A ausência de
recuperação observada entre fragmentos não autoriza ignorar um defeito: o episódio
censurado continua inelegível quando sua cobertura depende de gap ou trecho
inválido. Uma redução sem amostra parcial válida conserva o início do evento e
continua censurada. `processing.json` registra o início original dos eventos e o
pleno inicial aparado (`LeadingFullThrottleTrimSeconds`).

Um freio cujas amostras estão todas a pleno não cria episódio sozinho. Seus IDs
continuam auditados, e `Brake=True` não interrompe pleno válido: o contador
`BrakeSamplesDuringFullThrottle` e as limitações tornam esse caso visível.
Um mínimo de velocidade com acelerador pleno também não cria intervenção.

A associação ao marcador respeita esta ordem: anchor dentro do episódio;
episódio a até 0,5 s; mínimo `complete` dentro de episódio vizinho cujo anchor
temporalmente mais próximo seja aquele marcador, sem empate. A proximidade usa
o intervalo observado do platô, sem inventar um instante único. Um episódio pode
receber vários marcadores; episódios alternativos para o mesmo marcador tornam
a associação ambígua. `CandidatePositions` e `PlausibleCandidateCount` participam
da conferência. `multiple_ordered_candidates` isoladamente não exclui anchors.

Sem associação e com entorno observado utilizável, registra-se
`no_detected_intervention`. Cobertura insuficiente, eventos excluídos ou censura
impedindo a correspondência geram `insufficient_data`; conflitos geram
`ambiguous`. Eventos com `METRIC_EXCLUSION_TOKENS`, anchors distantes, gaps,
amostras compartilhadas e candidatos truncados não sustentam decisões.
`MappingStatus=mapped` sozinho não certifica qualidade.

Ausência de dado não é ausência de intervenção. Depois de um episódio censurado,
a falta de episódio só vira `no_detected_intervention` se houver pleno sustentado
observado (mesmos limiares do pleno) entre a censura e o anchor; caso contrário,
`insufficient_data` com `censored_episode_without_sustained_return`. Anchors entre o
início de um trecho car `invalid` e o próximo episódio elegível também ficam
insuficientes (`anchor_after_invalid_car_data`): nos congelamentos de Roggia, as
posições congelam e depois se atrasam, e o anchor da T5 cai depois da passagem real.

Cada associação persiste `EpisodeOffsetSeconds` (negativo antes do início do
episódio, zero dentro, positivo após o fim) e as distâncias aos episódios
anterior/posterior, com sua elegibilidade. Isso permite auditar quanto cada estado
depende da margem de 0,5 s sem refazer o pipeline.

O pleno usa `Throttle >= 95%`, reutilizando o padrão da 4.2. A sequência deve
conter ao menos três amostras válidas, duração observada de pelo menos 0,75 s
entre primeiro e último `SessionTime` e nenhum gap interno >1 s. Throttle >100%,
trechos `invalid` e quedas abaixo do limiar interrompem a sequência. Quedas rasas
sem evento de redução também interrompem, com contagem e contrafactual diagnóstico
persistidos. Não há interpolação, resampling ou uso de `Distance`.

Todas as sequências observadas são preservadas, inclusive abaixo dos limiares.
Isso permite reaplicar duração e piso de amostras sem refazer os eventos.
Os campos de pleno de `throttle_recovery` fornecem contexto; não substituem essa
medição entre episódios. Duração observada não é garantia de continuidade física.

### Votos, estados e pontes

Com as duas associações válidas (`EvidenceStatus=eligible`), a decisão da volta
(`LapDecision`) é assimétrica. Um pleno sustentado válido entre os episódios basta
para `separate`, mesmo que haja gap, trecho inválido ou episódio intermediário
censurado em outro ponto do intervalo. `join` exige o mesmo episódio ou cobertura
integral do intervalo, sem amostra inválida nem intermediário censurado; sem
isso, a volta se abstém (`insufficient_data` ou `inconclusive`). A decisão é
reaplicável a outros limiares: com limiar maior, uma volta com gap só continua
`separate` se seu pleno observado o atingir. Durações de voltas com gap são
limites inferiores. `inconclusive`, `insufficient_data` e
`marker_without_intervention` são abstenções, nunca uniões por falta de evidência.

Cada piloto usa a mediana das durações elegíveis das suas voltas e recebe um
único voto. Antes da mediana, o maior trecho que cumpre o piso de amostras é
selecionado; se nenhum cumprir, a duração operacional é zero. O maior trecho sem
esse piso também fica persistido para diagnóstico. Votos com uma única volta
recebem aviso. Com pelo menos três pilotos elegíveis, taxa de separação **>2/3**
decide `separate` e **<1/3** decide `join`; igualdades ficam `ambiguous`.
Menor suporte produz `insufficient_support`.

O estado de cada marcador também equilibra pilotos: um piloto intervém quando
mais da metade das suas voltas elegíveis têm episódio associado. Os mesmos
limites entre pilotos produzem `intervention_observed`,
`no_detected_intervention`, `intermittent_intervention` ou `insufficient_evidence`.
Assim, uma frequência intermediária no total de voltas não implica estado
intermitente por consenso.

Marcadores participantes são ligados somente por decisões `join`. Passagens
permanecem em linhas próprias, e uma fronteira `bridge` compara os participantes
vizinhos por cima delas. Um marcador `insufficient_evidence` nunca é pulado.
Intermitentes com fronteira sem suporte admitem uma ponte adicional, conservando
sua condição provisória. As adjacências originais continuam como diagnósticos;
`IsStructuralBoundary` identifica as usadas para formar grupos.

Fronteiras indecididas não são convertidas em separações definitivas. Um grupo
é `confirmed` somente com todas as fronteiras internas e externas decididas;
os demais são `provisional`. A ligação último→primeiro marcador é
`not_evaluated`, portanto os grupos junto à linha de chegada continuam
provisórios quanto a essa fronteira. Não se juntam voltas diferentes.

### Saídas e execução

Partição: `data/processed/corner_complexes/season=YYYY/round=RR/Q/`.
Algoritmo e schemas da 5.3A: versão 1, com tipos Arrow explícitos inclusive vazios.
A versão foi mantida na revisão de 2026-11-12 porque a etapa ainda não havia sido
publicada; o fingerprint de implementação invalidou as saídas anteriores.

| Arquivo | Unidade e conteúdo |
| --- | --- |
| `marker_states.parquet` | Marcador; contagens, observações por volta (com deslocamentos anchor→episódio), votos dos pilotos e estado |
| `boundary_observations.parquet` | Volta × fronteira adjacente/ponte; associações, episódios/eventos, sequências de pleno, cobertura, intermediários censurados, decisão da volta e limitações |
| `driver_boundary_votes.parquet` | Piloto × fronteira; mediana, dispersão observada, voltas utilizadas e voto |
| `boundary_consensus.parquet` | Fronteira; suporte, votos, taxa, estado e papel estrutural, incluindo a volta não avaliada |
| `corner_complexes.parquet` | Complexo, grupo provisório ou passagem; membros, fronteiras e vizinhos |
| `processing.json` | Proveniência, parâmetros, hashes, episódios, associações, auditoria e resumo |

```powershell
python scripts/process_corner_complexes.py --season 2026 --round 13
python scripts/process_corner_complexes.py --season 2026 --round 1
python scripts/process_corner_complexes.py --season 2026 --round 13 --force
python scripts/process_corner_complexes.py --season 2026 --all
```

No Windows, `python` pode ser substituído por `.venv\Scripts\python.exe`.
`--project-root` seleciona outra raiz; `--all` descobre somente dados locais de Q.
Interlagos/round 20, sem push laps selecionadas, produz cinco Parquets vazios
tipados. Ambiguidades de dados não são falhas fatais.

| Parâmetro | Padrão |
| --- | ---: |
| `--full-throttle-threshold` | 95 |
| `--min-full-throttle-duration-seconds` | 0.75 |
| `--min-full-throttle-samples` | 3 |
| `--max-gap-seconds` | 1.0 |
| `--association-margin-seconds` | 0.5 |
| `--min-eligible-drivers` | 3 |
| `--join-rate` | 1/3 |
| `--separate-rate` | 2/3 |

O fingerprint cobre entradas, recibos dependentes, implementações, parâmetros e
versões das bibliotecas. Entradas e saídas intactas permitem `skipped`; mudança
relevante invalida automaticamente; `--force` regenera os cinco produtos.
Raw, seleção, eventos, anchors e mínimos permanecem preservados.

### Validação comparativa e limites

O [notebook comparativo da 5.3A](notebooks/step_5_3a_corner_complexes.ipynb) fica
na raiz de `notebooks/` porque compara Monza 2026/Q (round 13, 96 push laps) e
Austrália 2026/Q (round 1, 101 push laps). Lê os resultados persistidos, audita
proveniência e preservação de raw/processed por snapshot, mostra cobertura,
fronteiras, passagens, votos, mapas XY e casos de qualidade. A sensibilidade
reutiliza as funções de voto/consenso do pacote sobre durações persistidas,
comparando 0,25–1,50 s, piso de amostras e limites de consenso. Abaixo de cerca
de 0,5 s, o piso de três amostras pode dominar a decisão. O notebook também
reaplica a regra anterior (qualquer defeito no intervalo abstém) como
contrafactual e mostra a dependência da margem de associação: distribuição de
`EpisodeOffsetSeconds` e estados dos marcadores em 0,25/0,50/0,75 s, em primeira
ordem, a partir dos vizinhos persistidos.

A calibração exploratória anterior usava blocos simplificados de throttle,
sem descontar defeitos nem usar os eventos 4.x. Ela é referência de plausibilidade,
não alvo. Em particular, o estado de T5 da Austrália depende dos votos por piloto,
e T2 pode compartilhar o episódio de T1. Em Monza, um anchor T9 após a recuperação
não ganha associação por um mínimo cujo anchor mais próximo seja T8: o fallback
não é permissão para ampliar a margem até reproduzir o traçado conhecido.

### Correções após revisão independente (2026-11-12)

Uma revisão da primeira entrega recontou o pleno no raw e reagregou votos com
código independente (tudo conferiu) e encontrou três problemas, corrigidos aqui:

1. **Episódio iniciado ainda a pleno.** A 4.2 começa a redução logo após o máximo;
   com acelerador em 99% na reta, o episódio da Parabolica do HAM11 começava no
   início da reta e engolia 10,7 s de pleno, associando o T10 à Parabolica.
   Agora a redução começa na primeira amostra abaixo de 95%.
2. **Ausência de intervenção após dado censurado.** Em COL2/5/8/14 e GAS2, a T5
   de Roggia contava como passagem; o voto do COL na T5 era "sem intervenção"
   apenas com voltas congeladas. Em BOR2, um gap cortava a recuperação da
   Parabolica e a T11 a 87% de acelerador virava passagem. Agora esses casos são
   `insufficient_data`.
3. **Separações válidas descartadas.** Qualquer gap ou amostra inválida no
   intervalo descartava a volta, mesmo com pleno válido de vários segundos (67
   voltas, quase todas por gap). Agora o pleno sustentado basta para `separate`.

Antes/depois, com a versão anterior preservada fora de `data/`: grupos e passagens
idênticos nos dois circuitos; nenhum consenso estrutural mudou. Mudaram a
adjacência diagnóstica T10→T11 de Monza (`ambiguous` 1/2 → `insufficient_support`,
2 pilotos), a T2→T3 da Austrália (18 → 19 pilotos) e 80 decisões por volta: 67
abstenções viraram `separate`; HAM8 T6→T7 foi de `join` (0,60 s) a `separate`
(3,20 s); o falso `join` do HAM11 em T10→T11 virou `marker_without_intervention`;
11 voltas `marker_without_intervention` viraram `insufficient_data`. Na T5 de
Monza, o COL deixa de votar (só tinha voltas congeladas) e a GAS2 sai da
contagem: 20/20 pilotos sustentam intervenção. Os episódios continuam 617 e 817;
79 tiveram pleno inicial aparado, 14 deles com 0,75 s ou mais.

### Resultados verificados em 2026-11-12

Os dois rounds terminaram com status `success`. Os quadros incluem todas as
adjacências, pontes e fechamento. **J/S** são votos de união/separação; a taxa
usa somente pilotos elegíveis. A mediana é a mediana das durações operacionais
por piloto. Fronteiras diagnósticas de passagens não formam complexos.

**Monza**

| Fronteira | Tipo / papel | J/S | Elegíveis | Separação | Pleno mediano (s) | Estado |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| T1→T2 | adjacent / estrutural | 22/0 | 22 | 0.00% | 0.000 | join |
| T2→T3 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T3→T4 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T4→T5 | adjacent / estrutural | 20/0 | 20 | 0.00% | 0.000 | join |
| T5→T6 | adjacent / estrutural | 0/20 | 20 | 100.00% | 3.990 | separate |
| T6→T7 | adjacent / estrutural | 0/22 | 22 | 100.00% | 3.160 | separate |
| T7→T8 | adjacent / estrutural | 0/22 | 22 | 100.00% | 11.180 | separate |
| T8→T9 | adjacent / estrutural | 22/0 | 22 | 0.00% | 0.000 | join |
| T9→T10 | adjacent / diagnóstico | 3/0 | 3 | 0.00% | 0.000 | join |
| T10→T11 | adjacent / diagnóstico | 0/2 | 2 | 100.00% | 9.360 | insufficient_support |
| T2→T4 | bridge / estrutural | 0/20 | 20 | 100.00% | 12.610 | separate |
| T9→T11 | bridge / estrutural | 0/22 | 22 | 100.00% | 11.681 | separate |
| T11→T1 | wrap / diagnóstico | 0/0 | 0 | — | — | not_evaluated |

**Austrália**

| Fronteira | Tipo / papel | J/S | Elegíveis | Separação | Pleno mediano (s) | Estado |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| T1→T2 | adjacent / estrutural | 19/0 | 19 | 0.00% | 0.000 | join |
| T2→T3 | adjacent / estrutural | 0/19 | 19 | 100.00% | 5.920 | separate |
| T3→T4 | adjacent / estrutural | 19/0 | 19 | 0.00% | 0.000 | join |
| T4→T5 | adjacent / diagnóstico | 0/15 | 15 | 100.00% | 2.039 | separate |
| T5→T6 | adjacent / diagnóstico | 0/13 | 13 | 100.00% | 3.160 | separate |
| T6→T7 | adjacent / diagnóstico | 4/0 | 4 | 0.00% | 0.000 | join |
| T7→T8 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T8→T9 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T9→T10 | adjacent / estrutural | 19/0 | 19 | 0.00% | 0.000 | join |
| T10→T11 | adjacent / estrutural | 0/19 | 19 | 100.00% | 7.020 | separate |
| T11→T12 | adjacent / estrutural | 0/19 | 19 | 100.00% | 2.401 | separate |
| T12→T13 | adjacent / estrutural | 0/19 | 19 | 100.00% | 1.580 | separate |
| T13→T14 | adjacent / estrutural | 19/0 | 19 | 0.00% | 0.000 | join |
| T4→T6 | bridge / estrutural | 0/19 | 19 | 100.00% | 6.080 | separate |
| T6→T9 | bridge / estrutural | 0/19 | 19 | 100.00% | 15.640 | separate |
| T14→T1 | wrap / diagnóstico | 0/0 | 0 | — | — | not_evaluated |

Monza identificou T1/T2, T4/T5, T6, T7, T8/T9 e T11, preservando T3/T10 como
passagens. Austrália identificou T1/T2, T3/T4, T6, T9/T10, T11, T12 e T13/T14,
com T5/T7/T8 como passagens. Primeiro e último grupos permanecem provisórios
somente pela fronteira de fechamento não avaliada.

Nas 15 voltas congeladas de Roggia, T4 e T5 ficam com `insufficient_data` e
T4→T5 se abstém. Na Austrália, T12 permanece separada mesmo quando há somente
alívio; COL17 conserva 1,48 s/6 amostras de pleno T12→T13 apesar do freio
observado. A T5 tem intervenções em parte das voltas, mas só 4/19 votos por
intervenção; T2 tem 18/19. Esses estados não afirmam ausência absoluta de
intervenção nem substituem a geometria.

Associações em Monza: 784 associated, 74 insufficient_data, 197 sem episódio e
1 ambiguous; na Austrália, 1.045, 85, 273 e 11. Doze associações de Roggia
recebem `anchor_after_invalid_car_data`; cinco delas (T5 de COL2/5/8/14 e GAS2)
antes contavam como passagem. `censored_episode_without_sustained_return` retirou
outras quatro passagens (ANT15 T9/T10, BOR2 T11 e LEC23 T7). As 20 ausências após
censura com pleno sustentado antes do anchor continuam passagens (T3/T10 de Monza;
T2/T5/T7/T8 da Austrália). Em 67 voltas, `separate` veio de um pleno sustentado
válido, apesar de defeito em outro trecho do intervalo.

A estrutura é estável de 0,25 a 1,25 s. Em 1,50 s, T12→T13 fica ambígua
(10/19 votos de separação), enquanto a estrutura de Monza permanece estável.
A adjacência diagnóstica T9→T10 de Monza fica ambígua em 0,25/0,50 s; ela não
é uma fronteira estrutural, pois T10 é passagem. O contrafactual de quedas
rasas não alterou votos ou consenso, e reaplicar a regra anterior de cobertura
só reduz pilotos/voltas elegíveis, sem mudar estados. Essas sensibilidades ficam
no notebook, sem regenerar os eventos ou transformar os limiares em regras universais.

A margem de associação foi reexecutada em cópia temporária dos dados (0,25 e
0,75 s): grupos e passagens idênticos nos dois circuitos. Só a T2 da Austrália
muda de estado: intermitente (9/19) em 0,25 s, 18/19 em 0,5 s e 19/19 em 0,75 s,
sempre participando de T1/T2. Em primeira ordem, o notebook reproduz exatamente o
persistido em 0,5 s e estima 7/19 em 0,25 s, pois não refaz o fallback por mínimo.

O notebook executa 14 células de código e sete figuras, inspecionadas. A auditoria
conferiu 1.172 sequências de pleno no raw, 1.434 episódios (848 iniciados por
freio; nenhum elegível começa em pleno sem freio) e sete ligações por mínimo, e
preservou os 272 arquivos raw/processed. Uma recontagem independente fora do
pacote reproduziu todas as 2.667 decisões por volta, 1.048 durações, os votos, os
estados e os grupos. A mudança de código invalidou os recibos sem `--force`; a
segunda execução fez skip; `--force` em cópia gerou Parquets idênticos byte a
byte. Ruff aprovado.

A identificação ainda depende da cobertura, da associação temporal e dos limiares
operacionais. A auditoria espacial completa 5.1.1 permanece pendente; coordenadas
não são corrigidas. A generalização em Suzuka e Austin/COTA, sem regras próprias
para esses circuitos, está na seção seguinte. A 5.3B, tipologia geométrica,
features, comparações de estilo e Machine Learning não são implementados nesta etapa.

## Generalização da 5.3A — Suzuka e Austin

Em 2026-11-12 o fluxo existente foi executado em Suzuka (round 3, Japanese Grand
Prix) e Austin/COTA (round 18, United States Grand Prix), **sem alterar código,
parâmetros, limiares ou schemas**:

```powershell
python scripts/collect_data.py --season 2026 --round 3 --session Q
python scripts/process_qualifying.py --season 2026 --round 3
python scripts/collect_push_telemetry.py --season 2026 --round 3
python scripts/process_telemetry_events.py --season 2026 --round 3
python scripts/process_throttle_events.py --season 2026 --round 3
python scripts/map_corner_anchors.py --season 2026 --round 3
python scripts/process_speed_minima.py --season 2026 --round 3
python scripts/process_corner_complexes.py --season 2026 --round 3
```

Os mesmos comandos foram usados com `--round 18`. Como na Austrália, a coleta sem
telemetria deixou os marcadores sem Distance; depois da telemetria seletiva, o
circuito foi completado com `collect_circuit(load_session(2026, R, "Q",
telemetry=True))` e `collect_event(2026, R, "Q")`, usando o cache da sessão.
As CLIs 4.1/4.2 retornaram 1 por status `partial` de qualidade, sem erro de
processamento por volta; 5.1, 5.2 e 5.3A terminaram `success`. Uma nova execução
fez skip em todas as etapas, sem carregar o FastF1.

| Produto persistido | Suzuka (round 3) | Austin (round 18) |
| --- | --- | --- |
| Voltas raw / válidas | 324 / 126 | 280 / 94 |
| Push laps / pilotos | 107 / 22 | 84 / 22 |
| Telemetrias com car e pos | 107/107 | 84/84 |
| Marcadores (Distance completo) | 18 | 20 |
| Frenagens complete/incomplete | 998/66 | 865/13 |
| Eventos de acelerador | 3.810 | 3.365 |
| Anchors mapped/ambiguous/unmapped | 1.579/347/0 | 1.361/319/0 |
| Mínimos prominent/weak/sem classe | 718/435/412 | 724/511/162 |
| Episódios 5.3A (elegíveis) / sem marcador | 928 (678) / 258 | 884 (849) / 43 |
| Associações associated/sem intervenção/insuficientes/ambíguas | 1.114/294/518/0 | 1.103/505/71/1 |

A condição seca foi inferida pelos compostos, sem dado de chuva, nos dois rounds.
Os quadros seguem o formato da seção anterior; a mediana é a das durações
elegíveis por piloto, usada no voto.

**Suzuka**

| Fronteira | Tipo / papel | J/S | Elegíveis | Separação | Pleno mediano (s) | Estado |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| T1→T2 | adjacent / estrutural | 21/0 | 21 | 0.00% | 0.000 | join |
| T2→T3 | adjacent / estrutural | 0/15 | 15 | 100.00% | 2.240 | separate |
| T3→T4 | adjacent / estrutural | 18/0 | 18 | 0.00% | 0.000 | join |
| T4→T5 | adjacent / estrutural | 22/0 | 22 | 0.00% | 0.000 | join |
| T5→T6 | adjacent / estrutural | 21/1 | 22 | 4.55% | 0.000 | join |
| T6→T7 | adjacent / estrutural | 19/3 | 22 | 13.64% | 0.000 | join |
| T7→T8 | adjacent / estrutural | 0/22 | 22 | 100.00% | 5.350 | separate |
| T8→T9 | adjacent / estrutural | 21/1 | 22 | 4.55% | 0.000 | join |
| T9→T10 | adjacent / estrutural | 0/14 | 14 | 100.00% | 3.570 | separate |
| T10→T11 | adjacent / estrutural | 14/0 | 14 | 0.00% | 0.000 | join |
| T11→T12 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T12→T13 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T13→T14 | adjacent / estrutural | 22/0 | 22 | 0.00% | 0.000 | join |
| T14→T15 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T15→T16 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T16→T17 | adjacent / estrutural | 22/0 | 22 | 0.00% | 0.000 | join |
| T17→T18 | adjacent / diagnóstico | 2/0 | 2 | 0.00% | 0.000 | insufficient_support |
| T11→T13 | bridge / estrutural | 0/22 | 22 | 100.00% | 9.710 | separate |
| T14→T16 | bridge / estrutural | 0/22 | 22 | 100.00% | 13.539 | separate |
| T18→T1 | wrap / diagnóstico | 0/0 | 0 | — | — | not_evaluated |

**Austin**

| Fronteira | Tipo / papel | J/S | Elegíveis | Separação | Pleno mediano (s) | Estado |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| T1→T2 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T2→T3 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T3→T4 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T4→T5 | adjacent / diagnóstico | 10/0 | 10 | 0.00% | 0.000 | join |
| T5→T6 | adjacent / estrutural | 20/1 | 21 | 4.76% | 0.000 | join |
| T6→T7 | adjacent / estrutural | 14/8 | 22 | 36.36% | 0.660 | ambiguous |
| T7→T8 | adjacent / estrutural | 21/0 | 21 | 0.00% | 0.000 | join |
| T8→T9 | adjacent / estrutural | 22/0 | 22 | 0.00% | 0.000 | join |
| T9→T10 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T10→T11 | adjacent / diagnóstico | 0/0 | 0 | — | — | insufficient_support |
| T11→T12 | adjacent / estrutural | 0/22 | 22 | 100.00% | 11.670 | separate |
| T12→T13 | adjacent / estrutural | 0/22 | 22 | 100.00% | 1.470 | separate |
| T13→T14 | adjacent / estrutural | 22/0 | 22 | 0.00% | 0.000 | join |
| T14→T15 | adjacent / estrutural | 2/20 | 22 | 90.91% | 1.090 | separate |
| T15→T16 | adjacent / diagnóstico | 0/5 | 5 | 100.00% | 2.080 | separate |
| T16→T17 | adjacent / diagnóstico | 6/0 | 6 | 0.00% | 0.000 | join |
| T17→T18 | adjacent / diagnóstico | 3/0 | 3 | 0.00% | 0.000 | join |
| T18→T19 | adjacent / diagnóstico | 1/2 | 3 | 66.67% | 2.080 | ambiguous |
| T19→T20 | adjacent / estrutural | 0/22 | 22 | 100.00% | 2.000 | separate |
| T1→T5 | bridge / estrutural | 0/21 | 21 | 100.00% | 7.600 | separate |
| T9→T11 | bridge / estrutural | 0/22 | 22 | 100.00% | 5.821 | separate |
| T15→T17 | bridge / estrutural | 0/12 | 12 | 100.00% | 2.559 | separate |
| T17→T19 | bridge / estrutural | 0/12 | 12 | 100.00% | 3.761 | separate |
| T20→T1 | wrap / diagnóstico | 0/0 | 0 | — | — | not_evaluated |

| Circuito | Complexos | Curvas isoladas | Passagens |
| --- | --- | --- | --- |
| Suzuka | T1/T2\*, T3–T7, T8/T9, T10/T11, T13/T14, T16/T17\* | — | T12, T15, T18 |
| Austin | T5/T6\*, T7/T8/T9\*, T13/T14 | T1\*, T11, T12, T15, T17, T19, T20\* | T2, T3, T4, T10, T16, T18 |

Asterisco indica grupo provisório. Os grupos das extremidades são provisórios
porque o fechamento da volta não é avaliado. Em Austin, T5/T6 e T7/T8/T9 também
são provisórios, porque a fronteira T6→T7 entre eles é `ambiguous`.

**Plausibilidade.** Em Suzuka, a estrutura acompanha o traçado:

- a primeira curva dupla (T1/T2);
- as S-curves com a Dunlop (T3–T7, com T3 intermitente: 14 de 22 pilotos);
- as Degner (T8/T9);
- a dobra antes do hairpin (T10, intermitente) somada ao hairpin (T11);
- a Spoon (T13/T14) e a chicane Casio (T16/T17);
- 200R, 130R e a última curva (T12, T15, T18) como passagens em Q.

Em Austin, o início dos "esses" (T2–T4) é feito sem intervenção pela maioria
(7 de 22 intervêm na T4). T5–T9 se divide na T6→T7, cujo pleno mediano (0,66 s)
fica logo abaixo do limiar. T13/T14 formam complexo. Hairpin, T12, T15, T19 e
T20 são isoladas, e a T17 é intermitente (9 de 22 pilotos), com pontes avaliadas
por 12 pilotos.

**Sensibilidade (somente no notebook).** De 0,25 a 1,50 s:

- Suzuka só muda em 0,25 s, quando a T4→T5 fica `ambiguous` e divide as S-curves.
- Em Austin, a T6→T7 é `separate` em 0,25 s, `ambiguous` em 0,5–0,75 s e `join` a
  partir de 1,0 s, quando T5–T9 formam um complexo.
- A T14→T15 vira `join` a partir de 1,25 s (T13/T14/T15), e a T12→T13 fica
  `ambiguous` em 1,5 s.

O padrão de 0,75 s continua plausível, não universal.

**Qualidade da fonte em Suzuka.** A 4.1 classificou 198 trechos de canais do
carro como `invalid`: Speed/RPM/nGear constantes com freio a velocidade constante
ou throttle 104. Eles atingem 68 das 107 voltas e 21 dos 22 pilotos (só HAM não
tem), somam cerca de 828 s e chegam a 71 s seguidos (OCO11). Austin tem 4
trechos, Monza 18 e a Austrália 1. Por isso, 26,9% das associações e 37,2% das
decisões por volta de Suzuka ficam com dado insuficiente, contra 4,2% e 7,7% em
Austin. O consenso por piloto absorve a perda: as fronteiras estruturais de
Suzuka têm 14 a 22 pilotos elegíveis. Dos 258 episódios sem marcador, 250 são
inelegíveis e 173 carregam `frozen_car_channels`; 119 começam dentro de um
trecho invalid.

**Fallback por mínimo.** Em 16 voltas de Suzuka, a T7 (Dunlop) se associa ao
episódio da T6 pelo mínimo de velocidade, com o anchor 0,5–1,5 s depois do
retorno ao pleno. Não há pleno sustentado dentro do episódio; a BOR16 tem uma
amostra isolada de 96%. O `join` segue a definição do método, mas depende do
fallback; a T6→T7 tem 19 de 22 votos `join`.

**Bloqueios reais: nenhum.** A primeira tentativa de coleta falhou por bloqueio
do IP no live timing com VPN ligada (ver Autenticação F1 TV), sem relação com o
pipeline. Os marcadores próximos do cruzamento em viaduto de Suzuka não
confundiram a 5.1: T10 e T15 têm 15% e 6% de anchors ambíguos. O maior índice é
o do hairpin T11 (50%), padrão de curvas lentas também visto em Austin e na
Austrália.

O [notebook de generalização](notebooks/step_5_3a_generalization_austin_suzuka.ipynb)
é somente leitura. Ele:

- confere hashes, schemas e recibos dos quatro circuitos com 5.3A;
- reproduz votos, consenso e grupos com as funções do pacote;
- mede os canais congelados e confere no raw o trecho mais longo;
- examina as fronteiras disputadas, o fallback da T7 e a sensibilidade ao limiar;
- desenha, para Suzuka, Austin, Monza e Austrália, o **mapa do traçado com
  complexos (azul), curvas isoladas (laranja) e passagens (losango cinza)**. As
  zonas coloridas são os episódios de intervenção de uma volta de referência; o
  tracejado marca grupo provisório e o marcador meio preenchido, intervenção
  intermitente.

São 9 células de código e 6 figuras, inspecionadas. O snapshot preservou os 499
arquivos raw/processed. Uma recontagem independente fora do pacote, não
persistida, reproduziu todas as decisões por volta, votos, estados e grupos dos
dois rounds. Ruff aprovado.

## Etapa 5.3B — passagens por volta nas regiões da 5.3A

A 5.3B transforma cada registro estrutural da 5.3A (complexo, grupo provisório
ou passagem) em **uma passagem por push lap**. Cada passagem traz intervalos
observáveis e rastreáveis para a associação definitiva de eventos (5.4) e para as
features (etapa 6). Não altera os complexos, não cria complexos por piloto e não
calcula features.

### Janelas

| Janela | Como é determinada | O que não é |
| --- | --- | --- |
| Referência | Pontos médios temporais entre os anchors externos de registros vizinhos (último anchor de um, primeiro do seguinte). O primeiro e o último registro são limitados pela primeira e pela última amostra car da volta. | Entrada ou saída física da curva; ligação última→primeira curva |
| Local | Primeiro e último anchor do registro ± `anchor_context_seconds` (1 s), dentro da referência | Tempo de passagem pela curva |
| Operacional | União dos episódios 5.3A associados aos marcadores do registro naquela volta | Extensão geométrica da curva |

- **Janela de referência.** Partilha a volta: o fim de um registro é o início do
  seguinte. Usa intervalo semiaberto, e o último registro inclui o fim da volta.
  Os limites dependem só dos anchors, nunca do estilo de outro piloto. Um anchor
  com alerta bloqueante não define limite (o mesmo critério da 5.3A:
  `anchor_data_gap`, `distant_observed_anchor`, `shared_position_sample`,
  `candidate_pool_limited`, `no_ordered_assignment`); o lado fica ausente e
  registrado.
- **Janela operacional.** Reaproveita os episódios persistidos no recibo da 5.3A
  e não reassocia eventos por sobreposição.
  - **Início:** primeira amostra de intervenção (`Brake=True` ou acelerador abaixo
    de 95%), já sem o pleno inicial corrigido na revisão da 5.3A.
  - **Fim:** primeiro retorno observado a ≥95%.
  - **Confirmação do pleno:** registrada à parte, com os limiares herdados da 5.3A
    (≥0,75 s, ≥3 amostras, gaps ≤1 s), procurando até o próximo episódio ou o fim
    da volta.
  - **Incerteza de amostragem:** brackets `Earliest/Latest` (amostra anterior e
    amostra observada).
  - **Vários episódios:** um registro pode reunir mais de um episódio; o pleno
    interno entre eles fica em `MaxInternalFullThrottleSeconds`.
  - **Censura:** à esquerda quando um marcador anterior do registro tem dado
    insuficiente ou a amostra anterior ao início é inválida ou separada por gap; à
    direita quando um marcador posterior tem dado insuficiente.

### Intervenção por volta e episódios compartilhados

`RowType` e `IdentificationStatus` vêm da 5.3A e não mudam. A intervenção é uma
observação da volta, em `InterventionStatus`:

| Status | Significado |
| --- | --- |
| `observed` | Há episódio próprio; uma passagem também pode ter intervenção numa volta |
| `not_detected` | Todos os marcadores sem intervenção, com janela local coberta; `NoDetectedIntervention=True` |
| `shared_with_neighbor` | O episódio da passagem pertence ao grupo vizinho |
| `insufficient_data` | A intervenção não pôde ser determinada |

`NoDetectedIntervention=True` não prova que o piloto nunca freou; significa que
nenhuma intervenção foi observada nas condições definidas.

Quando o mesmo episódio está associado a marcadores de dois registros na volta, a
janela não é cortada nem duplicada:
- se um dos registros é passagem, ela cede o episódio ao grupo;
- se são dois grupos, o episódio fica nos dois, marcado `shared_episode_unresolved`,
  e a 5.4 decide.

`SharedEpisodeWith` lista os vizinhos envolvidos. Episódios 5.3A sem marcador e
mínimos 5.2 dentro da janela de referência ficam em `CandidateEpisodeIds` e
`CandidateMinimumNumbers`, sem atribuição definitiva.

### Qualidade da passagem

`PassageQualityStatus` é independente do status estrutural:

- `insufficient_data`: intervenção indeterminada, ou, sem janela operacional
  própria, anchor inutilizável ou janela local não coberta.
- `partial`: dados utilizáveis com ressalvas, como janela de referência com gap
  ou trecho inválido, janela censurada, marcador interno sem associação ou, com
  intervenção observada, defeito fora da janela operacional.
- `complete`: nenhum desses problemas.

Gaps e trechos car `invalid` são avaliados por passagem, com o mesmo critério de
cobertura da 5.3A (`interval_quality`), e nunca descartam a volta inteira.

### Saídas e execução

Partição: `data/processed/complex_regions/season=YYYY/round=RR/Q/`, com
`complex_passages.parquet` (uma linha por volta × registro, schema tipado versão 1)
e `processing.json`. O recibo traz versões, parâmetros (próprios e herdados da 5.3A),
hashes de seleção, telemetrias, fontes e implementação, contagens por status,
cobertura por piloto e registro, motivos de limitação e episódios compartilhados.

```powershell
python scripts/process_complex_regions.py --season 2026 --round 13
python scripts/process_complex_regions.py --season 2026 --round 13 --force
python scripts/process_complex_regions.py --season 2026 --all
python scripts/process_complex_regions.py --season 2026 --round 13 --anchor-context-seconds 0.5
```

O único parâmetro próprio é `--anchor-context-seconds` (padrão 1.0). Os limiares de
pleno e gap são lidos do recibo da 5.3A, para não divergir. A etapa só roda com a
5.3A atual: mesma seleção, mesmas telemetrias, saídas e implementação conferidas
por hash; anchors, mínimos e recibo de qualidade idênticos aos que a 5.3A consumiu.
Fonte desatualizada gera produto vazio tipado e status `partial`. Sem push laps
(Interlagos), o produto é vazio e o status `success`. O processamento é offline,
com skip por fingerprint, regeneração com `--force` e escrita atômica.

### Resultados verificados em 2026-11-12

| | Monza | Austrália | Austin | Suzuka |
| --- | ---: | ---: | ---: | ---: |
| Voltas × registros = passagens | 96×8 = 768 | 101×10 = 1.010 | 84×16 = 1.344 | 107×9 = 963 |
| complete / partial / insufficient | 643/81/44 | 843/113/54 | 1.216/75/53 | 539/166/258 |
| Utilizáveis (complete + partial) | 94,3% | 94,7% | 96,1% | 73,2% |
| Janelas operacionais (com 2+ episódios) | 542 (28) | 700 (47) | 764 (85) | 509 (99) |
| Sem intervenção / episódio cedido a grupo | 181/1 | 251/5 | 494/33 | 193/3 |
| Episódios compartilhados (disputas entre grupos) | 1 (0) | 5 (0) | 38 (9) | 3 (0) |
| Pleno confirmado após o retorno | 537 | 674 | 698 | 497 |
| Ultrapassam a referência (início/fim) | 0/6 | 2/35 | 133/188 | 1/70 |

Conferências pedidas, todas atendidas:

- **Monza:** T1/T2 é uma única passagem operacional para LEC e HAM. Em 7 de 9
  passagens, os dois mínimos ficam na mesma janela (LEC17: 83 km/h `weak` e 74 km/h
  `prominent`). As voltas congeladas de Roggia (COL, GAS, SAI, ALB) não ficam
  `complete`. T3/T10 continuam passagens; T6 e T7, regiões distintas.
- **Austrália:** T9/T10 e T13/T14 agrupados. A T12 é a mesma região para todos,
  e 77 de 93 janelas observadas começam sem freio (NOR e PIA só aliviam).
- **Austin:** T5/T6 e T7/T8/T9 continuam separados e provisórios. A T4 cede o
  episódio a T5/T6 em 24 voltas, e 9 voltas têm um episódio único de T5 a T9 para
  a 5.4.
- **Suzuka:** T3–T7 é uma unidade com os cinco marcadores e anchors acessíveis.
  As regiões congeladas são identificadas por passagem; 86 das 107 voltas têm
  regiões completas ao lado das comprometidas, e a T15 continua representada.

O [notebook da 5.3B](notebooks/step_5_3b_complex_regions.ipynb) é offline e somente
leitura, com 11 células de código e 11 figuras inspecionadas. Ele confere schemas,
hashes, identidade estrutural, partição da volta e invariantes. Mostra cobertura
por piloto e registro, gráficos de velocidade/acelerador/freio com as três janelas
(Monza T1/T2, Austrália T9–T12, Austin T4–T9, Suzuka) e passagens sem intervenção,
e encerra com a prontidão para a 5.4.

Validação, sem gravar em `data/`:

- **Recontagem independente:** um script fora do pacote reproduziu as 4.085 linhas
  dos quatro circuitos em 21 campos (janelas, posse, retorno, confirmação,
  brackets, censura, cobertura, candidatos e status), sem divergência.
- **Cópia dos dados:**
  - sem mudança, fez skip;
  - `--force` gerou Parquet idêntico byte a byte;
  - mudar `--anchor-context-seconds` invalidou;
  - saída corrompida ou apagada foi regenerada;
  - saída 5.3A ou recibo 4.1 alterados geraram `partial` com fonte desatualizada.
- **Dados reais:** `--all` fez skip nos cinco rounds; os 499 arquivos anteriores
  mantiveram hash e mtime. Ruff aprovado.

**Limitações e prontidão para a 5.4.**

- As janelas de referência são computacionais; ultrapassagens da operacional são
  esperadas onde os marcadores são próximos.
- A janela local é aproximada.
- A associação de marcadores é a da 5.3A, inclusive a margem de 0,5 s.
- Ficam para a 5.4:
  - as 9 disputas entre grupos de Austin;
  - os episódios candidatos (33, 61, 29 e 243 passagens em Monza, Austrália,
    Austin e Suzuka);
  - os retornos não sustentados seguidos de candidato (2, 19, 4 e 10), como o
    alívio antes da Dunlop em ANT2;
  - os mínimos candidatos, que incluem `weak` e sem classe.

## Etapa 5.4 — associação de eventos e mínimos às passagens

A 5.4 associa às passagens da 5.3B os eventos de frenagem (4.1), os eventos de
acelerador (4.2) e os mínimos de velocidade (5.2). Não cria detectores, não
altera complexos, janelas, timestamps, durações ou proeminências e não calcula
features. Cada observação original recebe um status de associação (`assigned`,
`ambiguous` ou `unassigned`), um método e um motivo. A qualidade fica em campos
próprios.

### Eventos

As regras são aplicadas nesta ordem:

| Situação do evento | Decisão (`AssignmentStatus` / método ou motivo) |
| --- | --- |
| Tem `frozen_car_channels` ou `throttle_above_100` (o horário é artefato) | `unassigned` / `excluded_event` |
| Pertence a um episódio 5.3A ligado a uma única passagem | `assigned` / `via_operational_episode` |
| Pertence a um episódio reivindicado por dois grupos (Austin) | `ambiguous` / `disputed_episode` |
| Pertence a um episódio censurado sem passagem | `unassigned` / `ineligible_episode` |
| Pertence a um episódio elegível sem passagem, contíguo a uma janela operacional | `assigned` / `contiguous_candidate_episode` |
| Idem, contíguo a duas passagens | `ambiguous` / `contiguous_to_multiple_passages` |
| Idem, separado por pleno sustentado ou sem cobertura | `unassigned` / `separated_by_sustained_full_throttle` ou `contiguity_not_verifiable` |
| Fora de episódios e contido em uma única janela operacional | `assigned` / `inside_operational_window` |
| Fora de episódios e de janelas | `unassigned` / `outside_operational_windows` |

O código também prevê alguns motivos de borda, que não ocorreram nos quatro
circuitos: `no_operational_window_in_lap`, `missing_5_3a_event_record`,
`missing_event_interval`, `multiple_operational_windows`,
`episodes_in_different_passages` e `no_candidate_passage`.

- **Junção.** O caminho é evento → episódio da 5.3A (`EventIds` persistidos no
  recibo) → passagem da 5.3B (`OperationalEpisodeIds`). A identidade
  `<EventType>:<EventNumber>` evita colisões entre 4.1 e 4.2. Um evento que toca
  dois episódios recebe `event_in_multiple_episodes`.
- **Contiguidade.** Usa a janela operacional mais próxima antes e depois do
  episódio. Não pode haver pleno sustentado entre eles, pelos limiares da 5.3A
  (≥95%, ≥0,75 s, ≥3 amostras, gaps ≤1 s), e o trecho precisa estar coberto. É
  uma regra temporal, não prova de pertencimento físico.
- **Overlap.** Segue a frenagem relacionada (`RelatedBrakeEventNumber`) quando
  ela está atribuída. Um overlap sem passagem passa a `via_related_braking`; um
  overlap em outra passagem fica `ambiguous` (`related_braking_in_other_passage`).
- **Freio só com acelerador pleno.** Os freios que a 5.3A identifica nessa
  condição nunca iniciam episódio. Na 5.4 recebem a limitação
  `braking_only_at_full_throttle`, e a passagem recebe
  `braking_only_at_full_throttle_present`. Status e elegibilidade não mudam.

Nada é desempatado por ordem, rótulo, número de marcadores ou ponto médio.

### Mínimos

| Posição do platô (`PlateauStartSessionTimeSeconds`) | Decisão |
| --- | --- |
| Uma janela operacional | `assigned` / `inside_operational_window` |
| Duas janelas operacionais | `ambiguous` / `multiple_operational_windows` |
| Janela local (anchors ±1 s) de passagem `not_detected` ou `shared_with_neighbor` | `assigned` / `inside_local_window` |
| Janela local de passagem `insufficient_data` | `unassigned` / `intervention_undetermined_passage`, com a passagem candidata |
| Fora de janelas | `unassigned` / `outside_windows` |

A classe de proeminência não é exigida, e os mínimos `weak`, sem classe e
`incomplete` ficam preservados. O contexto de ±3 s da 5.2 não é usado como prova
de pertencimento. Em passagens `insufficient_data`, a janela local vem de anchors
possivelmente comprometidos, e a passagem não pode virar "sem intervenção". Por
isso o mínimo não é atribuído, e a passagem recebe
`minima_in_undetermined_local_window`.

### Associação e qualidade

- `EventEligible`: evento não excluído e `complete`.
- `MinimumEligible`: mínimo `complete`.
- A elegibilidade é independente do status de associação. Um evento pode estar
  `assigned` e não ser elegível.
- A passagem traz `PassageQualityStatus` e `InterventionStatus` da 5.3B. Lista
  vazia significa nada atribuído. `insufficient_data` significa informação
  ausente, e as listas `Ambiguous*` guardam candidatos sem decisão.

### Saídas e execução

Partição: `data/processed/complex_associations/season=YYYY/round=RR/Q/`.

| Arquivo | Uma linha por | Conteúdo |
| --- | --- | --- |
| `event_assignments.parquet` | evento 4.1/4.2 das push laps | Identidade (`SourceProduct`, `EventType`, `EventNumber`, `EventId`), status, limitações e brackets originais, `EventExcluded`, `EventEligible`, `EpisodeIds`, `RelatedBrakeEventId` e a atribuição (`AssignedComplexId`, `CandidateComplexIds`, `AssignmentStatus`, `AssignmentMethod`, `AssignmentReason`, `AssignmentLimitations`) |
| `minimum_assignments.parquet` | mínimo da 5.2 | Valores originais (`MinSpeedKmh`, `ProminenceKmh`, `ProminenceClass`, `MinimumStatus`, platô e limitações), `MinimumEligible` e a atribuição |
| `passage_associations.parquet` | passagem da 5.3B | Identificação e status herdados, listas por categoria (`BrakingEventIds`, `ThrottleReductionEventIds`, `ThrottleRecoveryEventIds`, `CoastingEventIds`, `BrakeThrottleOverlapEventIds`, `MinimumNumbers`), `AmbiguousEventIds`, `AmbiguousMinimumNumbers`, contagens e `AssociationLimitations` |

O `processing.json` registra:

- versões e parâmetros herdados (a etapa não tem parâmetros próprios);
- hashes de seleção, telemetrias, fontes, implementação e saídas;
- contagens por status, tipo, método, motivo e limitação;
- decisões de contiguidade, disputas e cobertura por piloto e registro;
- a metodologia.

```powershell
python scripts/process_complex_associations.py --season 2026 --round 13
python scripts/process_complex_associations.py --season 2026 --round 13 --force
python scripts/process_complex_associations.py --season 2026 --all
```

A etapa só roda com fontes atuais:

- a 5.3B, com mesma seleção, telemetrias, saída, implementação e schema;
- o recibo da 5.3A referido por ela;
- os eventos 4.x e os mínimos 5.2 com os hashes que as etapas anteriores consumiram.

Fonte desatualizada gera produtos vazios tipados e status `partial`. Sem push laps
(Interlagos), os produtos ficam vazios com status `success`. O processamento é
offline, com skip por fingerprint, regeneração com `--force` e escrita atômica.

### Resultados verificados em 2026-11-12

| | Monza | Austrália | Austin | Suzuka |
| --- | ---: | ---: | ---: | ---: |
| Eventos assigned / ambiguous / unassigned | 2.833 / 0 / 198 | 3.592 / 6 / 254 | 3.903 / 128 / 212 | 3.690 / 0 / 1.184 |
| Eventos atribuídos | 93,5% | 93,3% | 92,0% | 75,7% |
| Via episódio / contiguidade / janela | 2.829 / 4 / 0 | 3.542 / 50 / 0 | 3.903 / 0 / 0 | 3.679 / 6 / 5 |
| Excluídos / censurados / fora / separados | 34 / 124 / 32 / 8 | 6 / 152 / 66 / 30 | 8 / 130 / 42 / 32 | 436 / 583 / 147 / 18 |
| Mínimos assigned / ambiguous / unassigned | 651 / 0 / 628 | 978 / 0 / 481 | 1.042 / 47 / 308 | 931 / 0 / 634 |
| Mínimos por janela operacional / local | 632 / 19 | 954 / 24 | 947 / 95 | 917 / 14 |
| Mínimos em janela local de `insufficient_data` | 27 | 66 | 17 | 202 |
| Freios só a pleno marcados (atribuídos) | 6 (0) | 16 (0) | 10 (0) | 40 (2) |

Conferências pedidas, todas atendidas:

- **Monza.** LEC17 T1/T2 tem `braking:1` e `braking:2`, reduções 1 e 4,
  recuperações 3 e 5, overlap 2 e os mínimos M4 (83 km/h, `weak`) e M5 (74 km/h,
  `prominent`) na mesma passagem. HAM5 segue o mesmo padrão. Os 32 eventos com
  `frozen_car_channels` ficam excluídos, com os tokens preservados. A T4/T5 das
  voltas congeladas fica `insufficient_data`, sem atribuições, e não vira
  ausência de frenagem. T3/T10 estão nas 96 voltas.
- **Austrália.** NOR e PIA têm o mesmo `ComplexId`. Na T9/T10, PIA freia nas 7
  voltas, e NOR só na volta 2. As 19 passagens observadas sem frenagem têm redução
  atribuída. Na T12, 10 dos 11 mínimos são `weak`. As 35 passagens com mínimos
  quase empatados preservam os dois identificadores, como HAM24 na T1/T2
  (175/175 km/h).
- **Austin.** Nenhuma das 9 disputas teve atribuição exclusiva: 128 eventos e 47
  mínimos ficam `ambiguous`, com as duas candidatas, sem dupla contagem.
- **Suzuka.** Nas 243 passagens com episódios candidatos, 885 eventos vêm de
  trechos comprometidos (532 censurados e 353 excluídos), 6 entram por
  contiguidade, como a Dunlop de ANT2, e 4 ficam separados. Em RUS5, T1/T2, T3–T7
  e T16/T17 seguem utilizáveis ao lado das regiões congeladas. A T15 não tem
  eventos atribuídos.

O [notebook da 5.4](notebooks/step_5_4_complex_associations.ipynb) é offline e
somente leitura, com 13 células de código e 9 figuras inspecionadas. Confere as
dez regras de integridade contra os produtos de origem e traz:

- gráficos temporais que separam episódios, eventos e mínimos (LEC17 e HAM5,
  NOR14 e PIA16, NOR5 e PIA16 em Austin, ANT2 e RUS5);
- tabelas de mínimos, cobertura e mapa dos pares prioritários;
- a prontidão para a etapa 6.

Validação, sem gravar em `data/`:

- **Recontagem independente.** Um script fora do pacote reproduziu as decisões dos
  16.000 eventos, 5.700 mínimos e 4.085 passagens, inclusive listas, contagens,
  limitações e elegibilidade, sem divergência.
- **Cópia dos dados:**
  - sem mudança, fez skip;
  - `--force` gerou Parquets idênticos byte a byte;
  - saída corrompida ou apagada foi regenerada idêntica;
  - 5.3B ou 4.2 alteradas geraram `partial` vazio.
- **Dados reais.** `--all` fez skip nos cinco rounds. Fora de
  `complex_associations`, nenhum arquivo de `data/` mudou. Ruff aprovado.

**Limitações e prontidão para a etapa 6.**

- A janela local é aproximada.
- Os mínimos de passagens `insufficient_data` não são atribuídos, 94 deles
  `complete` em Suzuka.
- `braking_only_at_full_throttle` só marca o evento.
- Austin T5/T6 e T7–T9 dependem de uma fronteira ambígua da 5.3A. Por causa dela,
  NOR fica com uma única passagem utilizável nesses registros.
- A etapa 6 ainda define fórmulas, a regra de comparabilidade (≥2 passagens
  utilizáveis por piloto) e o uso de ambíguos e limitações.

## Etapa 6 — features de pilotagem por passagem

A Etapa 6 gera **uma linha por passagem da 5.3B** (push lap × registro estrutural
da 5.3A), com oito medidas nas unidades originais. Toda passagem é preservada. As
medidas temporais trazem brackets de incerteza, e cada ausência fica `null`, com
motivo próprio. A etapa não normaliza, não faz clustering nem testes estatísticos;
isso fica para a Etapa 7.

### Features

| Feature | Definição | Fonte | Tem valor quando |
| --- | --- | --- | --- |
| `AssociatedMinSpeedKmh` | Menor `MinSpeedKmh` entre os mínimos `assigned` e elegíveis; guarda os números de todos | 5.4 (valores da 5.2) | há mínimo elegível atribuído |
| `AnchorSpeedKmh` | Menor `Speed` entre as amostras car válidas mais próximas de cada anchor do registro, a até 0,25 s | raw + 5.1 | todos os anchors têm amostra válida e a passagem não é `insufficient_data` |
| `BrakeObserved` | `True`, `False` ou `null` (Unknown), sempre com motivo em `BrakeObservedStatus` | 5.4 | sempre há status |
| `BrakeDurationSeconds` | Soma dos brackets `BrakeDurationMin/MaxSeconds` das frenagens confiáveis da passagem | 4.1 + 5.4 | `BrakeObserved = True` e o total é sustentável |
| `LiftMinThrottlePct` | Menor `ThrottleMinPercent` das reduções atribuídas | 4.2 + 5.4 | `BrakeObserved = False` e houve alívio |
| `InterventionStartOffsetSeconds` | Início da janela operacional menos o primeiro anchor do registro (com sinal) | 5.3B + 5.1 | intervenção observada, início não censurado |
| `RecoveryTimeSeconds` | `TimeToFullThrottle` da recuperação cujo retorno ao pleno encerra a janela operacional | 4.2 + 5.3B | recuperação final delimitada |
| `OperationalDurationSeconds` | Retorno ao pleno menos início da janela operacional | 5.3B | janela não censurada; é contexto, não feature de estilo |

Interpretação das features:

- **`AnchorSpeedKmh`** é a velocidade perto do marcador, não a velocidade de apex. A
  amostra precisa ser válida pela mesma máscara da 5.3A: relógio monotônico,
  throttle entre 0 e 100 e fora dos trechos congelados do recibo 4.1. Também são
  excluídas as duas pontas de cada salto implausível de `Speed`. Não há
  interpolação. Em complexos com vários marcadores, o valor só existe se todos
  tiverem amostra; senão o status é `partial_anchor_coverage`. Nas passagens
  `insufficient_data`, a amostra válida mais próxima de um trecho congelado não
  representa o marcador: na Roggia congelada de Monza, dava 131–183 km/h, contra
  104–124 km/h nas voltas normais.
- **`InterventionStartOffsetSeconds`** é um deslocamento temporal em relação ao
  marcador, não o ponto de frenagem no espaço. O valor −1,8 s significa só que a
  primeira intervenção (primeira amostra com `Brake=True` ou acelerador abaixo de
  95%, definição corrigida da 5.3A) ocorreu 1,8 s antes do anchor.
- **Múltiplas intervenções.** A duração da frenagem soma as frenagens distintas, sem
  incluir o intervalo entre elas. A recuperação usa só a recuperação final, a que
  coincide com o retorno ao pleno da 5.3B, sem somar as parciais.

### `BrakeObserved`

| Valor | Quando |
| --- | --- |
| `True` | Pelo menos uma frenagem `assigned`, elegível e sem `braking_only_at_full_throttle` (`observed_braking`) |
| `False` | Passagem `observed` ou `not_detected`, utilizável, sem frenagem confiável e sem evidência conflitante (`no_braking_observed`) |
| `null` | `insufficient_data`, `shared_with_neighbor`, `ambiguous_assignment` (episódio não resolvido ou candidato ambíguo), `ineligible_braking`, `unassigned_braking_in_reference` (frenagem não atribuída, como a congelada, tocando a janela de referência), `suspect_braking_only` ou `censored` |

Quando falta um lado da janela de referência (anchor vizinho bloqueado), a busca
por frenagens não atribuídas usa, nesse lado, o limite da janela local. A passagem
recebe então `brake_search_local_window_side`. A taxa de frenagem por piloto e
registro (`True / (True + False)`) é agregada só no notebook, nunca como feature
de cada volta.

### Ausências, brackets e eventos suspeitos

- Cada feature tem uma coluna `<Feature>Status`, com vocabulário fixo:
  - `available`;
  - não aplicável: `not_applicable_no_braking`, `not_applicable_braking_present`
    e `not_applicable_no_intervention`;
  - desconhecido ou comprometido: `brake_status_unknown`, `insufficient_data`,
    `ambiguous_assignment`, `censored`, `ineligible_event`/`ineligible_minimum`,
    `not_delimited`, `no_assigned_minimum`, `no_detected_lift`,
    `no_final_recovery`, `no_valid_car_sample`, `partial_anchor_coverage`,
    `first_anchor_unusable` e `contiguous_intervention_before_window`.
- Valores ausentes nunca viram zero, média ou mediana. Um alívio até 0% sem freio
  é uma medição real.
- As features temporais guardam `Min`/`Max`, e a estimativa central é o ponto
  médio. A duração da frenagem só é calculada quando o total se sustenta: fica
  `null` se outra frenagem relevante for ambígua, inelegível ou não atribuída na
  referência.
- Os freios `braking_only_at_full_throttle` ficam fora das métricas, listados em
  `SuspectBrakingEventIds`. A elegibilidade da 5.4 não muda.
- `FeatureLimitations` registra:
  - `includes_ceded_episode`: grupo que recebeu o episódio de uma passagem, como
    a T4 de Austin;
  - `intervention_before_operational_start` e `intervention_after_operational_exit`:
    episódios atribuídos por contiguidade fora da janela, como a Dunlop de ANT2;
  - `suspect_braking_ignored`;
  - `brake_search_local_window_side`.

### Saídas e execução

Partição: `data/processed/driving_features/season=YYYY/round=RR/Q/`, com
`driving_features.parquet` (schema Arrow explícito, versão 1, inclusive vazio) e
`processing.json`. A linha traz:

- identidade e `Team`;
- contexto da 5.3B (`RecordOrder`, `RowType`, `IdentificationStatus`,
  `PassageQualityStatus`, `InterventionStatus`);
- as oito features, com status e brackets;
- IDs de origem: `AssociatedMinimumNumbers`, `BrakingEventIds`, `LiftEventIds` e
  `RecoveryEventId`;
- contagem de anchors.

O recibo registra versões, o parâmetro, a cadeia de hashes das fontes,
disponibilidade e motivos por feature, auditoria dos anchors, eventos suspeitos,
cobertura por piloto e registro e o hash da saída.

```powershell
python scripts/process_driving_features.py --season 2026 --round 13
python scripts/process_driving_features.py --season 2026 --round 13 --force
python scripts/process_driving_features.py --season 2026 --all
python scripts/process_driving_features.py --season 2026 --round 13 --max-anchor-speed-delta-seconds 0.5
```

O único parâmetro próprio é `--max-anchor-speed-delta-seconds`, com padrão de 0,25 s.
A auditoria dos 5.948 anchors utilizáveis mostrou a amostra car mais próxima a
0,066 s na mediana e 0,227 s no percentil 99. As fontes são conferidas em cadeia:

- recibo e saídas da 5.4 (seleção, telemetrias e implementação atuais);
- pelos hashes registrados nela: a 5.3B, a 4.1, a 4.2 e o recibo de qualidade;
- pelos hashes da 5.3B: os anchors da 5.1 e o `marker_states` da 5.3A.

Fonte desatualizada gera produto vazio tipado e status `partial`. Sem push laps
(Interlagos), o produto fica vazio com `success`. Há skip por fingerprint,
regeneração com `--force` e escrita atômica.

### Resultados verificados em 2026-11-12

| | Monza | Austrália | Austin | Suzuka |
| --- | ---: | ---: | ---: | ---: |
| Passagens (push laps) | 768 (96) | 1.010 (101) | 1.344 (84) | 963 (107) |
| `AssociatedMinSpeedKmh` | 557 | 688 | 808 | 508 |
| `AnchorSpeedKmh` | 715 | 930 | 1.283 | 661 |
| `BrakeObserved` True / False / Unknown | 538 / 178 / 52 | 588 / 347 / 75 | 681 / 553 / 110 | 483 / 193 / 287 |
| `BrakeDurationSeconds` | 536 | 583 | 676 | 444 |
| `LiftMinThrottlePct` | 3 | 103 | 64 | 15 |
| `InterventionStartOffsetSeconds` | 539 | 683 | 743 | 469 |
| `RecoveryTimeSeconds` | 535 | 678 | 739 | 486 |
| `OperationalDurationSeconds` | 532 | 665 | 736 | 449 |
| Anchors aceitos / rejeitados pela tolerância | 1.021 / 10 | 1.364 / 27 | 1.642 / 5 | 1.710 / 169 |
| Freios suspeitos referenciados | 6 | 16 | 10 | 36 |

Largura mediana dos brackets por passagem:

- 0,60 s na duração da frenagem (0,68 s em Suzuka);
- 0,56–0,60 s na recuperação e na duração operacional;
- 0,28 s no início relativo.

Casos conferidos:

- **Monza, LEC17 T1/T2.** `AssociatedMinSpeedKmh = 74` (mínimos 4 e 5), frenagem
  de 3,62 s [3,04–4,20] somando `braking:1` e `braking:2`, início −2,06 s e
  recuperação de 2,50 s (`throttle_recovery:5`). HAM e LEC têm medianas de
  frenagem de 3,34 e 3,36 s. T3 e T10 têm velocidade no anchor em 92 e 93 das 96
  voltas. As 15 passagens da Roggia congelada ficam sem nenhuma métrica.
- **Austrália, T9/T10.** PIA freia nas 7 voltas (0,22–0,66 s). NOR só na volta 2;
  nas outras, alivia até 0% sem frear. Na T12, 31 passagens têm freio, de 12
  pilotos, e 61 são só alívio, com mediana de 36% de acelerador.
- **Austin.** As 18 passagens com episódio não resolvido ficam
  `ambiguous_assignment` em início, recuperação e duração, sem duração de
  frenagem artificial. A velocidade no anchor continua disponível em 17.
- **Suzuka.** A cobertura cai ao longo da volta. As regiões congeladas ficam sem
  métricas, ao lado de regiões utilizáveis da mesma volta, como em RUS5.

O [notebook da Etapa 6](notebooks/step_6_driving_features.ipynb) é offline e
somente leitura, com 13 células de código e 6 figuras inspecionadas. Ele traz:

- integridade, cobertura e motivos de ausência;
- distribuições e larguras dos brackets;
- Monza T1/T2 (HAM × LEC);
- Austrália T9/T10 (NOR × PIA) e T12;
- Austin e Suzuka;
- agregados por piloto e registro (N, mediana, mínimo, máximo, IQR e taxa de
  frenagem), com resumo dos pares;
- comparação das duas velocidades e prontidão para os modelos.

Nos três circuitos principais, as diferenças entre as medianas dos companheiros
são de 0,03–0,22 s na frenagem, 0,13–0,44 s na recuperação e 1,25–3,0 km/h no
anchor, em geral menores que a dispersão entre voltas (IQR). O contraste mais
nítido é a escolha discreta entre frear e aliviar.

Validação, sem gravar em `data/`:

- **Recontagem independente.** Um script fora do pacote, sem importar
  `f1_analysis`, recalculou a partir do raw e das fontes as oito features, os
  status, os IDs e os brackets das 4.085 passagens, sem divergência.
- **Cópia de Monza:**
  - a primeira execução gerou Parquet idêntico byte a byte ao real;
  - sem mudança, fez skip, e `--force` reproduziu o mesmo arquivo;
  - saída corrompida ou apagada foi regenerada idêntica;
  - mudar a tolerância invalidou, e voltar ao padrão restaurou o original;
  - 5.4, 4.2 ou 5.1 alteradas geraram `partial` vazio.
- **Dados reais.** `--all` fez skip nos cinco rounds, e fora de `driving_features`
  nenhum arquivo de `data/` mudou. Ruff aprovado.

**Limitações e preparação para a Etapa 7.**

- A resolução temporal (car a cada ~0,24 s) é da ordem das diferenças entre
  companheiros. Por isso, só medianas de várias voltas, nunca passagens isoladas.
- O freio é binário: há duração, não intensidade.
- Austin T5–T9 ficam sem features de intervenção nas 9 voltas disputadas. Suzuka
  segue como circuito complementar.
- **K-Means:** usar agregados de `AnchorSpeedKmh` (e de `AssociatedMinSpeedKmh`)
  por registro. A escala é feita entre registros, sem z-score dentro do registro.
  Os 43 registros têm pelo menos 10 passagens com velocidade, de 5 pilotos.
- **GMM:** usar features de intervenção, com normalização por região ou relativa
  ao companheiro decidida na Etapa 7. `LiftMinThrottlePct` e
  `BrakeDurationSeconds` são condicionais e não devem ser preenchidas com zero.
  `OperationalDurationSeconds` não entra automaticamente.

## Etapa 7A — categorias de velocidade dos complexos com K-Means

A 7A agrupa os registros estruturais da 5.3A (complexos, grupos provisórios e
passagens) pela velocidade. O objetivo é dar contexto aos padrões de pilotagem
que o GMM vai estudar na 7B. As categorias são **operacionais e relativas aos
circuitos usados**: não medem raio, curvatura, downforce nem dificuldade.

A versão atual (algoritmo 2, de 2026-11-13) usa os 17 circuitos de 2026 com dados
e k=5. A versão 1 usava 4 circuitos e k=3 (veja o histórico no fim da seção).

### Dataset e modelo

- **Unidade:** um registro estrutural por circuito, com uma categoria para todos
  os pilotos e voltas. São 189 registros (188 classificados), não as 17.054
  passagens.
- **Feature única:** `RepresentativeAnchorSpeedKmh`.
  - Para cada piloto, a mediana de `AnchorSpeedKmh` (Etapa 6) no registro, se ele
    tiver pelo menos 2 passagens.
  - Depois, a mediana dessas medianas, para que pilotos com mais voltas não
    dominem.
  - A dispersão é o IQR das medianas dos pilotos. O mínimo associado entra só
    como descrição.
- **Cobertura:** pelo menos 10 passagens e 5 pilotos válidos. Abaixo disso, o
  registro continua no produto como `insufficient_data`, sem cluster. Só Mônaco
  T5–T8 fica de fora (4 pilotos e 9 passagens); o pior classificado tem 14
  pilotos e 43 passagens.
- **Modelo:** `sklearn.cluster.KMeans` em 1D, direto em km/h, sem scaler (em 1D a
  padronização não muda nenhuma atribuição). Usa `random_state = 42` e
  `n_init = 20`, avalia k = 2, 3, 4 e 5 com inércia, silhouette, tamanhos,
  centroides e faixas, e adota **k=5** por padrão (`CategoryParameters`).
- **Nomes:** saem da ordem dos centroides depois do treino. `ClusterId` guarda o
  rótulo original e `SpeedRank`/`SpeedCategory` a posição: `low`, `medium_low`,
  `medium`, `medium_high` e `high` com k=5 (`low`, `medium` e `high` com k=3).
- **Fronteira:** os limites entre categorias são os pontos médios entre
  centroides. `NearBoundary` marca o registro cuja distância ao limite mais
  próximo não supera a dispersão entre pilotos.

### Rounds sem contribuição

A 7A confere todos os rounds da temporada que têm recibo da Etapa 6. Um round só
deixa de contribuir sem bloquear o treino quando o motivo é comprovado pela
cadeia de recibos, todos com hash conferido:

| Motivo | Condição | Rounds |
| --- | --- | --- |
| `no_circuit_markers` | Etapa 6 `partial` e vazia; o recibo 5.3A declara `circuit_unavailable`, sem hash do circuito, e o arquivo bruto do circuito continua ausente; 5.3A vazia | Madri (14), Kuala Lumpur (16) |
| `no_push_laps` | Etapa 6 `success`; 5.3A com `selected_laps = 0`; 5.3A e Etapa 6 vazias | São Paulo (20) |

Esses rounds ficam em `rounds_without_contribution` no recibo e entram no
fingerprint. Se o circuito de Madri aparecer em `data/raw`, por exemplo, a prova
deixa de valer e a 7A fica `partial` até a cadeia ser reprocessada. Qualquer outra
falha continua gerando `partial`, sem treino e sem modelo: recibo ausente, hash,
schema, versão ou implementação divergentes, ou round vazio sem motivo
comprovado.

### Escolha de k

| k | Silhouette | Inércia | Tamanhos | Centroides (km/h) | Limites (km/h) |
| --- | ---: | ---: | --- | --- | --- |
| 2 | 0,674 | 224.281 | 95 / 93 | 115 / 250 | 183 |
| 3 | 0,609 | 108.531 | 84 / 50 / 54 | 108 / 203 / 277 | 156 / 240 |
| 4 | 0,563 | 66.904 | 71 / 32 / 48 / 37 | 101 / 165 / 230 / 290 | 133 / 197 / 260 |
| **5** | **0,565** | **40.021** | **43 / 41 / 34 / 44 / 26** | **88 / 129 / 190 / 247 / 299** | **109 / 160 / 219 / 273** |

O escolhido foi k=5. A decisão está documentada no
[notebook da escolha de k](notebooks/step_7a_k5_vs_k3.ipynb):

- **Não há grupos naturais.** Com 17 circuitos, a distribuição é contínua de 66
  a 342 km/h. O vazio de 127–150 km/h, que sustentava k=3 com 4 circuitos, tem
  agora 15 registros.
- **Utilidade para a 7B (critério principal).**
  - Com k=5, quatro categorias têm de 921 a 3.263 passagens com intervenção, em
    21 a 43 registros de 12 a 16 circuitos. Cada piloto dos pares prioritários
    tem de 43 a 212 passagens em cada uma.
  - Com k=3, a categoria alta tem só 337, em 15 registros.
- **Limites mais estáveis em km/h.**
  - No bootstrap, com as mesmas 300 reamostragens para os dois k, o desvio dos
    limites é de 5,6 a 7,6 km/h em k=5, contra 7,6 e 9,4 km/h em k=3.
  - Retirar um circuito muda no máximo 11 registros em k=5 (Miami), contra 17
    em k=3 (Silverstone).
- **Custos aceitos.**
  - Silhouette menor: 0,565 contra 0,609.
  - ARI mediano menor: 0,91 contra 0,96, com o mesmo p10 (0,68).
  - Mais registros perto da fronteira: 32 contra 16.

Um diagnóstico do ótimo global, por programação dinâmica, mostrou que em k=3 o
scikit-learn para numa solução local: Melbourne T5, a 240 km/h, fica do outro lado
do limite superior, e a inércia fica 0,01% acima do ótimo. Em k=5, o
scikit-learn encontra o ótimo exato.

### Resultados verificados em 2026-11-13

| Categoria | Centroide | Registros | Faixa | Complexos/grupos/passagens | Exemplos |
| --- | ---: | ---: | --- | --- | --- |
| Baixa | 88 km/h | 43 | 66–108 km/h | 26 / 17 / 0 | Mônaco T18/T19, Baku T4, Xangai T1–T3 |
| Média-baixa | 129 km/h | 41 | 110–155 km/h | 27 / 14 / 0 | Miami T1–T3, Barcelona T11/T12, Xangai T16 |
| Média | 190 km/h | 34 | 160–217 km/h | 18 / 8 / 8 | Spa T5/T6, Austin T19, Austrália T12 |
| Média-alta | 247 km/h | 44 | 224–271 km/h | 10 / 3 / 31 | Xangai T13, Monza T10, Baku T13 |
| Alta | 299 km/h | 26 | 276–342 km/h | 1 / 0 / 25 | Austin T3, Zandvoort T6, Miami T10 |

- **Por circuito:** 12 dos 17 circuitos têm registros nas cinco categorias.
  Barcelona e México ficam em duas.
- **Fronteira:** 32 registros (17%) ficam perto de um limite, de 6 a 10 por
  limite.
- **Agregação alternativa:** trocar a mediana das medianas pela mediana de todas
  as passagens muda as velocidades em no máximo 4,5 km/h e não altera nenhuma
  categoria.
- **Preparação para a 7B:** as categorias se ligam às passagens da Etapa 6 por
  `Season`, `Round`, `Session` e `ComplexId`.
  - Passagens com features de intervenção por categoria, da baixa à alta: 3.206,
    3.263, 2.190, 921 e 63.
  - A alta tem 63, das quais 53 vêm de Silverstone T9. Na 7B, ela ficou fora da
    comparação pareada e do classificador e entra só na análise de freio × alívio.

### Saídas e execução

Partição global da temporada: `data/processed/corner_categories/season=2026/Q/`,
com três arquivos.

- **`corner_categories.parquet`:** uma linha por registro. Traz identidade,
  `MarkerLabels`, `RowType`, cobertura, velocidade representativa, dispersão,
  `ClusterId`, `SpeedRank`, `SpeedCategory`, `CentroidKmh`,
  `BoundaryDistanceKmh`, `NearBoundary` e `ClassificationStatus`. O schema
  continua na versão 1.
- **`kmeans_model.joblib`:** o modelo do k escolhido.
- **`processing.json`:** versões, parâmetros, a cadeia de hashes de cada round,
  `rounds_without_contribution`, as avaliações de k, centroides, limites,
  contagens, registros perto da fronteira ou insuficientes, versões das
  bibliotecas e hashes dos artefatos.

```powershell
python scripts/train_corner_categories.py --season 2026
python scripts/train_corner_categories.py --season 2026 --force
python scripts/train_corner_categories.py --season 2026 --n-clusters 3
```

A 7A lê todos os `driving_features` da temporada. Cada round precisa ter saída e
schema conferidos e implementação atual. A cadeia segue pelo recibo da 5.3B até
o `corner_complexes` e o recibo da 5.3A.

- **Round sem contribuição comprovada:** fica no recibo, sem registros.
- **Qualquer outra fonte indisponível ou desatualizada:** status `partial`, sem
  treino nem modelo.
- **Registros insuficientes para o k escolhido:** status `insufficient_data`.

Há skip por fingerprint (inclui parâmetros e versões do scikit-learn e do
numpy), `--force` e escrita atômica. O `joblib` é pickle: só se carrega o
modelo produzido localmente, depois de conferir o hash.

Notebooks, offline e somente leitura:

- **[Notebook da 7A](notebooks/step_7a_kmeans_corner_categories.ipynb)** (12
  células de código, 4 figuras). Mostra:
  - integridade, incluindo a prova dos rounds sem contribuição, o hash antes do
    `joblib.load` e o `predict` reproduzindo as categorias;
  - dataset, distribuição e partições de k = 2 a 5;
  - categorias, resultados por circuito e registros perto da fronteira;
  - robustez;
  - comparação com a versão 1, reconstruída em memória;
  - preparação para a 7B, com os pares prioritários.
- **[Escolha de k](notebooks/step_7a_k5_vs_k3.ipynb)** (9 células de código, 4
  figuras). Compara k=3 e k=5 em métricas, ótimo global, estabilidade, utilidade
  para a 7B, interpretação e custos.

Validação, sem gravar em `data/` além do retreino:

- **Recontagem independente.** Um script fora do pacote, sem importar
  `f1_analysis` nem o scikit-learn, refez a agregação a partir dos Parquets da
  Etapa 6 e da 5.3A e calculou o ótimo exato do K-Means 1D por programação
  dinâmica.
  - Para k=5, inércia, silhouette, tamanhos, centroides, limites, categorias,
    IQR, `NearBoundary` e o cruzamento com `RowType` bateram, sem divergência.
  - Para k=2 e k=4 também bateram.
  - Para k=3, foi encontrado o ótimo local descrito acima.
- **Cópia no scratchpad:**
  - a primeira execução deu `success` com 188 registros e os três rounds sem
    contribuição;
  - sem mudança, fez skip, e `--force` gerou os mesmos arquivos;
  - os seguintes cenários geraram `partial`, sem modelo: um arquivo de circuito
    criado para Madri, o recibo da 5.3A de Interlagos alterado, `success` forjado
    no recibo da Etapa 6 de Kuala Lumpur e o hash de saída dele divergente;
  - restaurar a cópia voltou aos mesmos arquivos;
  - `--n-clusters 3` regenerou, e o padrão restaurou o k=5.
- **Dados reais.**
  - O retreino gerou Parquet e modelo idênticos aos da cópia.
  - Rodar de novo fez skip.
  - Só `corner_categories` mudou em `data/`.
- **Versão 1.** A reconstrução em memória com as funções do pacote reproduziu o
  produto da versão 1 (guardado antes do retreino): mesmas velocidades,
  categorias, `ClusterId`, `NearBoundary` e avaliação de k = 2 a 5.
- **Ruff** aprovado.

**Limitações.**

- A feature é a velocidade perto do marcador, não a velocidade de apex. Em
  complexos, é o menor valor entre os marcadores.
- As categorias valem para estes 17 circuitos. Marcadores para Madri ou Kuala
  Lumpur, ou um circuito novo, podem mudar centroides e limites.
- Xangai e Suzuka têm muitos canais congelados e menos passagens utilizáveis.
- A categoria alta é quase toda de passagens sem intervenção.
- 32 registros ficam perto da fronteira.
- O peso de cada circuito vem do número de registros (de 5 no México a 16 em
  Austin e Spa), não do número de push laps.

### Histórico: versão 1 (4 circuitos, k=3)

A primeira versão, também de 2026-11-13, foi treinada com Austrália, Suzuka, Monza
e Austin: 43 registros, k=3, limites de 141 e 220 km/h e silhouette de 0,635. k=3
foi escolhido porque o limite inferior caía num vazio real da distribuição
(127–150 km/h). A versão 1 exigia `success` em todos os rounds, o que impedia
treinar com a temporada completa.

Na versão 2, os 43 registros têm a mesma velocidade, e só a partição mudou:

- da baixa da v1, 11 continuam na baixa e 2 passam para a média-baixa;
- da média, 11 continuam na média e 2 passam para a média-baixa;
- da alta, 13 passam para a média-alta e 4 ficam na alta.

## Temporada 2026 completa — cobertura e teste do K-Means

Em 2026-11-13, a classificação dos rounds de 2026 já disputados (1 a 20) foi
coletada e processada até a Etapa 6 com as CLIs existentes, sem alterar código ou
parâmetros. A sequência por round foi:

1. `collect_data` (Q);
2. `process_qualifying`;
3. `collect_push_telemetry`;
4. complemento do circuito com a sessão em cache;
5. 4.1 → 6 com `--all`; os rounds já processados fizeram skip.

- **Chegam às features:** 17 circuitos, com 1.567 push laps, 17.054 passagens e
  189 registros estruturais.
- **Ficam de fora:**
  - Madri (14) e Kuala Lumpur (16), porque a fonte de geometria do FastF1 não tem
    os marcadores de curva desses circuitos (`circuit_unavailable`); a Etapa 6
    deles fica `partial` e vazia;
  - São Paulo (20), com pista molhada e sem push laps.
- **Qualidade:** Xangai, como Suzuka, concentra canais congelados (32% das
  passagens `insufficient_data`) e deve ser tratado como circuito complementar.
  Nos outros, as passagens insuficientes ficam entre 4% e 9%.

O [notebook de cobertura](notebooks/season_2026/season_2026_pipeline_coverage.ipynb)
mostra, por round:

- o status de cada etapa e as exclusões;
- a estrutura da 5.3A;
- a qualidade da telemetria e a cobertura das features;
- a comparabilidade dos pares de companheiros.

O [teste do K-Means](notebooks/season_2026/season_2026_step_7a_kmeans_all_circuits.ipynb)
recalcula a 7A em memória, com as funções do pacote, sobre os 188 registros
elegíveis:

| k | Silhouette | Centroides (km/h) | ARI mediano (bootstrap) | Mudam ao tirar um circuito (máx.) |
| --- | ---: | --- | ---: | ---: |
| 2 | 0,674 | 115/250 | 0,98 | 1 |
| 3 | 0,609 | 108/203/277 | 0,96 | 17 |
| 4 | 0,563 | 101/165/230/290 | 0,73 | 46 |
| 5 | 0,565 | 88/129/190/247/299 | 0,88 | 11 |

- **Distribuição:** ficou contínua; o vazio de 127–150 km/h desapareceu.
- **k=5:** ficou muito mais estável que com 4 circuitos (ARI de 0,74 para 0,88) e
  dá quatro categorias com intervenção suficiente para a 7B. A quinta categoria é
  de curvas de pé embaixo.
- **k=3:** mantém silhouette e ARI mediano maiores.
- **Relatividade:** com os limites de 17 circuitos, 7 dos 43 registros do modelo
  de 4 circuitos mudam de categoria sem mudar de velocidade.

Os valores de bootstrap desta tabela são os do teste exploratório. O notebook da
escolha de k usa as mesmas reamostragens para k=3 e k=5, e por isso dá ARI
mediano de 0,91 para k=5.

O teste levou à atualização da 7A, descrita na seção da Etapa 7A: a versão 2
trata Madri, Kuala Lumpur e São Paulo como rounds sem contribuição e usa os 17
circuitos com k=5. O notebook do teste continua reexecutável e reconstrói em
memória o modelo de 4 circuitos para a comparação.

## Etapa 7B — comparação de pilotagem entre companheiros de equipe

A 7B compara como os dois pilotos de uma mesma equipe intervêm nas curvas:
quando começam a intervenção, por quanto tempo freiam e quanto tempo levam da
reaplicação do acelerador até o pleno (o tempo de recuperação, `RecoveryTimeSeconds`;
não é o instante em que o piloto volta ao acelerador). A comparação é sempre feita
nos mesmos complexos, dentro das categorias de velocidade da 7A. Os resultados
são **associativos**: comparar companheiros reduz a influência do que a equipe
compartilha, mas não elimina diferenças de acerto do carro, pneus, condições de
pista e seleção das voltas.

### Por que não há GMM

O plano inicial era agrupar padrões de pilotagem com GMM. Um teste preliminar,
feito em memória antes da implementação, mostrou três problemas:

- **Observações piloto × complexo:** com as features relativas, o BIC ficou quase
  plano depois de k=2.
  - Os componentes tinham médias perto de zero e só separavam dispersão e cauda.
  - Eram instáveis entre sementes (ARI de 0,22 a 0,28).
  - Num controle com dados sem grupos e de cauda pesada, o BIC também escolheu
    vários componentes.
- **Perfis de piloto:** o BIC escolheu um único componente.
- **O sinal de piloto existe, mas é contínuo:** as medianas de cada piloto se
  repetem entre rounds pares e ímpares.

Por isso, a 7B usa uma comparação pareada e um classificador supervisionado por
par de companheiros.

### Dados e método

- **Passagens válidas:** com freio (`BrakeObserved = True`), com as três features
  (`InterventionStartOffsetSeconds`, `BrakeDurationSeconds` e
  `RecoveryTimeSeconds`) e nas categorias baixa, média-baixa, média e média-alta
  da 7A. A alta fica fora de A e B.
- **Observação:** piloto × registro (`Round`, `ComplexId`), com a mediana de pelo
  menos 2 passagens válidas.
- **Referência:** para cada par e registro, a mediana das observações dos
  **outros** pilotos (pelo menos 5), sem os dois companheiros. O valor relativo é
  a observação menos a referência.
- **Pares:** dois pilotos da mesma equipe no mesmo round, pela coluna `Team` da
  Etapa 6, somando os rounds em que correram juntos. Um par só é analisado com
  pelo menos 20 registros e 5 rounds em comum. NOR–PIA, RUS–ANT e HAM–LEC têm
  orientação fixa; os outros pares seguem a ordem alfabética.
- **A. Diferença pareada:**
  - mediana de A − B nos registros em comum, no total e por categoria (mínimo de
    10 registros);
  - intervalo de 95% por bootstrap de rounds (2.000 reamostragens);
  - porcentagem de registros com A > B e com A < B.
- **B. Classificador:**
  - `StandardScaler` + `LogisticRegression` (C=1) nas três features relativas;
  - validação deixando um round inteiro de fora, com AUC das previsões fora do
    treino;
  - permutação em blocos por round (troca A↔B no round inteiro e retreina), com
    1.000 permutações;
  - correção de Holm entre os pares de cada escopo;
  - coeficientes padronizados e estabilidade de sinal entre as validações.
- **C. Freio × alívio:** taxa de passagens com freio entre as passagens com
  intervenção observada, em todas as categorias classificadas (inclusive a alta),
  com pelo menos 3 passagens por piloto. Diferenças de pelo menos 50 pontos
  percentuais são destacadas.
- **D. Contexto:** quanto da variação vem da equipe e quanto do piloto (R² de
  ANOVA), e a correlação entre rounds pares e ímpares.
- **E. Sensibilidade:** A e B sem Xangai e Suzuka (`complementary_rounds`) e só
  com o Q1.
- **F. Dependência da categoria da 7A** (escopo principal, categorias com pelo
  menos 10 registros em comum):
  - **F1, heterogeneidade:** amplitude das medianas de A − B entre categorias.
    O nulo embaralha a categoria dos registros dentro de cada round, com Holm
    entre pares × features.
  - **F2, transferência:** AUC numa categoria com o modelo treinado em todas as
    categorias e sem ela, ambos deixando o round testado de fora. O nulo é a
    permutação em blocos por round, com Holm entre pares × categorias.
- **G. Robustez à incerteza temporal** (escopo principal). Cada feature é o ponto
  médio de um intervalo de amostragem (`...MinSeconds`/`...MaxSeconds`). A e B são
  refeitos com outros valores possíveis dentro desses intervalos:
  - **uniforme:** 200 sorteios independentes por passagem. O classificador é
    comparado ao p95 nulo da análise B. O sorteio acrescenta ruído, então os AUCs
    ficam um pouco abaixo dos do ponto médio;
  - **todos no mínimo / todos no máximo:** viés comum a todos os pilotos;
  - **extremos:** A no mínimo e B no máximo, e vice-versa. São os limites exatos
    da diferença pareada (pior caso). O classificador não é refeito nesse cenário,
    porque empurrar os pilotos para lados opostos cria uma diferença artificial.

Todos os sorteios usam sementes fixas por análise. As permutações rodam em
paralelo (`--n-jobs`), mas são sorteadas antes, e o resultado não depende do
número de processos.

### Resultados verificados em 2026-11-13

- **Pares:** 11 analisados, um por equipe, com 63 a 107 registros em comum. BEA–HIR,
  LIN–TSU e LAW–VER cobrem só 1 ou 2 rounds e ficam fora.
- **Contexto:**
  - o padrão de cada piloto é persistente (correlação de 0,86 a 0,93 entre rounds
    pares e ímpares);
  - a equipe explica de 13% a 18% da variação, e o piloto, de 18% a 21%;
  - no início da intervenção, quase tudo é da equipe.
- **Classificador:** 10 dos 11 pares são distinguíveis depois de Holm. O p95 nulo
  fica entre 0,58 e 0,64.

  | Par | AUC | p95 nulo | p de Holm |
  | --- | ---: | ---: | ---: |
  | COL–GAS | 0,777 | 0,623 | 0,011 |
  | BOT–PER | 0,741 | 0,635 | 0,014 |
  | RUS–ANT | 0,722 | 0,613 | 0,011 |
  | NOR–PIA | 0,718 | 0,617 | 0,011 |
  | HAD–VER | 0,708 | 0,630 | 0,014 |
  | LAW–LIN | 0,679 | 0,605 | 0,014 |
  | BEA–OCO | 0,658 | 0,607 | 0,011 |
  | BOR–HUL | 0,634 | 0,585 | 0,014 |
  | ALB–SAI | 0,621 | 0,586 | 0,033 |
  | HAM–LEC | 0,605 | 0,578 | 0,033 |
  | ALO–STR | 0,534 | 0,591 | 0,293 |

  A recuperação é a feature de maior peso em seis pares, e a frenagem em quatro.
- **Pares prioritários** (A − B, com IC de 95%):
  - **NOR − PIA:** a recuperação de NOR é 0,14 s mais curta (−0,21 a −0,09 s),
    em 75% dos registros, e freia 0,16 s a menos nas curvas lentas (−0,25 a −0,09 s).
  - **RUS − ANT:** a recuperação de RUS é 0,17 s mais curta (−0,28 a −0,12 s),
    em 77% dos registros, e freia 0,09 s por mais tempo (0,01 a 0,15 s).
  - **HAM − LEC:** HAM freia 0,25 s por mais tempo na baixa (0,04 a 0,33 s) e
    tem recuperação mais curta nas curvas médias. É o par prioritário menos
    distinguível.
- **Dependência da categoria (F):**
  - **F1:** 7 de 33 testes com p nominal abaixo de 0,05 (5 de frenagem, 2 de
    recuperação). Só HAM–LEC na frenagem resiste a Holm: +0,25 s na baixa, +0,14 s
    na média-baixa e −0,05 s na média. A recuperação é estável na maioria dos
    pares (NOR − PIA: −0,11, −0,15 e −0,16 s).
  - **F2:** em 25 de 33 casos, o AUC numa categoria muda no máximo 0,03 quando
    ela sai do treino (mediana da queda de −0,002), e em 21 desses 25 o AUC sem a
    categoria segue acima do acaso. Isso sugere que parte das características que
    distinguem os companheiros se generaliza entre velocidades, sem provar
    equivalência. A exceção relevante é HAM–LEC (queda de 0,07 na baixa e 0,06
    na média).
- **Robustez à incerteza temporal (G):**
  - **Sorteios uniformes:** as 15 diferenças cujo IC exclui zero mantêm o sinal em
    pelo menos 95% dos sorteios, e 14 seguem com o intervalo dos sorteios sem zero
    (a exceção é ALO–STR na recuperação).
  - **Classificador:** NOR–PIA, RUS–ANT, COL–GAS e BOT–PER ficam acima do p95 nulo
    em 100% dos sorteios, e LAW–LIN em 96%. Os pares mais fracos são mais
    sensíveis: HAD–VER 86%, ALB–SAI, BEA–OCO e BOR–HUL de 79% a 81%, HAM–LEC 74%.
  - **Viés comum:** o sinal se mantém em 33 de 33 diferenças com todos no mínimo e
    em 29 com todos no máximo. As 4 trocas são diferenças quase nulas.
  - **Pior caso:** o intervalo extremo contém zero nas 33 diferenças (largura
    mediana de 1,14 s). Os resultados pressupõem que os erros de medição não são
    sistematicamente opostos entre companheiros.
- **Freio × alívio:** os companheiros quase sempre fazem a mesma escolha. Há 12
  registros com diferença de pelo menos 50 pontos, quase todos em curvas médias e
  média-altas. Exemplo: na T9/T10 da Austrália, NOR freia em 1 de 7 passagens, e
  PIA em 7 de 7.
- **Sensibilidade:**
  - sem Xangai e Suzuka, os AUCs mudam no máximo 0,06, e 8 pares seguem
    significativos;
  - só com o Q1, os AUCs ficam parecidos, mas com bem menos registros, e só 3
    pares mantêm Holm abaixo de 0,05;
  - o sentido das diferenças dos pares prioritários se mantém nos três escopos.

### Saídas e execução

Partição da temporada: `data/processed/teammate_comparison/season=2026/Q/`.

- **`teammate_observations.parquet`:** escopo × par × registro × piloto, com
  mediana, referência sem o par e valor relativo de cada feature.
- **`teammate_differences.parquet`:** escopo × par × categoria × feature, com
  mediana de A − B, intervalo, porcentagens, contagens e status.
- **`teammate_classifier.parquet`:** escopo × par, com AUC, mediana e p95 do nulo,
  p, p de Holm, coeficientes, estabilidade de sinal e status.
- **`brake_lift_rates.parquet`:** par × registro, com as taxas de freio e a
  diferença.
- **`category_heterogeneity.parquet`:** par × feature (F1), com as categorias
  testadas, amplitude, nulo, p e p de Holm. As medianas por categoria ficam em
  `teammate_differences`.
- **`category_transfer.parquet`:** par × categoria (F2), com o AUC com e sem a
  categoria no treino, os nulos, p, p de Holm e a queda.
- **`bracket_robustness.parquet`:** par × cenário × alvo (G), com a estimativa, o IC
  nos cenários determinísticos, o intervalo dos sorteios, a fração com o mesmo sinal
  do ponto médio e, para o classificador, o p95 nulo e a fração de sorteios acima
  dele.
- **`processing.json`:** versões, parâmetros, cadeia de hashes, fingerprint,
  cobertura dos pares, resumo do classificador, contexto e versões das
  bibliotecas.

Nenhum modelo é serializado; os coeficientes ficam no Parquet.

```powershell
python scripts/compare_teammates.py --season 2026
python scripts/compare_teammates.py --season 2026 --force
python scripts/compare_teammates.py --season 2026 --n-jobs 4
```

A 7B lê o recibo e o produto da 7A e confere as saídas da Etapa 6 exatamente como
a 7A as consumiu, além da implementação atual da 7A. Qualquer divergência gera
`partial`, com os sete produtos vazios. Há skip por fingerprint, `--force` e
escrita atômica. A execução completa leva cerca de 4 minutos com 16 núcleos.

O [notebook da 7B](notebooks/step_7b_teammate_comparison.ipynb) é offline e
somente leitura, com 11 células de código e 7 figuras. Ele mostra:

- integridade e consistência interna dos produtos;
- cobertura dos pares e contexto equipe × piloto;
- diferenças pareadas dos pares prioritários;
- AUC contra o nulo e coeficientes;
- freio × alívio;
- dependência da categoria (F1 e F2);
- robustez à incerteza temporal (G);
- sensibilidades.

Validação, sem gravar em `data/` além da própria 7B:

- **Recontagem independente** dos três pares prioritários, fora do pacote e sem
  importar `f1_analysis`, a partir dos Parquets da Etapa 6 e da 7A. Bateram
  exatamente:
  - registros, valores relativos, medianas e porcentagens;
  - diferenças por categoria;
  - AUC (com validação própria e AUC por Mann-Whitney);
  - taxa de freio de NOR–PIA na T9/T10 da Austrália;
  - amplitude de F1 e AUCs de F2, também para ALB–SAI;
  - medianas dos cenários determinísticos de G (exatas) e do cenário uniforme,
    com sorteios próprios (muito próximas).
- **Cópia no scratchpad:**
  - resultados idênticos com 1 e com 16 processos, inclusive F;
  - acrescentar F não mudou nenhum byte dos quatro produtos anteriores, e
    acrescentar G não mudou nenhum byte dos seis;
  - a reexecução fez skip;
  - geraram `partial`: saída da Etapa 6 alterada, recibo da Etapa 6 alterado e
    produto da 7A alterado;
  - cada restauração voltou aos mesmos arquivos.
- **Dados reais:** os Parquets saíram idênticos aos da cópia, a reexecução fez
  skip e nada fora de `teammate_comparison` mudou.
- **Ruff** aprovado.

**Limitações.**

- As diferenças (0,03–0,17 s) são menores que a incerteza de uma passagem isolada
  (0,28–0,64 s). Elas se sustentam pela consistência em muitos registros e
  resistem a erros aleatórios e a vieses comuns (G), mas não a um viés
  sistemático oposto entre companheiros.
- A referência usa outros pilotos do mesmo circuito; não é previsão para uma
  curva desconhecida.
- A e B usam só passagens com freio. Na média-alta, os pares prioritários não têm
  registros suficientes.
- O AUC mede quão distinguíveis os companheiros são, não quem pilota melhor. As
  diferenças não foram relacionadas ao tempo de volta.
- F1 e F2 usam só baixa, média-baixa e média, com 12 a 42 registros por
  categoria; com Holm, poucos testes individuais são significativos.
- Em ALB–SAI, a transferência para a média-baixa depende de 7 registros de
  média-alta no treino: sem eles, o AUC cairia de 0,67 para 0,51.
- Os resultados valem para a classificação de 2026, com 17 circuitos.

## Notebook didático: a pipeline completa, passo a passo

O [notebook da pipeline completa](notebooks/full_pipeline_walkthrough.ipynb) executa
todas as etapas, da preparação das voltas de classificação até a 7B, para explicar o
processo. Diferentemente dos notebooks de validação, ele roda a pipeline de verdade,
mas numa **cópia temporária de `data/raw`**, criada na pasta temporária do sistema e
removida no fim. Assim, `data/raw` e `data/processed` do projeto não mudam.

- **Cada seção:** explica a etapa, chama a função do pacote (a mesma das CLIs),
  mostra um dicionário das colunas criadas com valores de exemplo, lista as
  validações e traz uma figura com legenda.
- **Exemplos:** NOR e PIA na Austrália (volta 25, a mais rápida de cada um no Q3) e
  o complexo T3–T4; a 7A e a 7B usam a temporada inteira.
- **7A e 7B por dentro:** os passos são refeitos em memória com as funções do pacote
  (velocidade representativa, k de 2 a 5, referência sem o par, bootstrap de rounds,
  padronização e regressão logística, validação por round, ROC e limiares,
  permutação em blocos, Holm, C a G) e conferidos contra os produtos gravados.
- **Glossário:** termos de domínio, de estatística e de aprendizado de máquina.
- **Não executado:** a coleta, que exige credenciais F1 TV e rede.

Executado em 2026-11-16 em 10,3 minutos (66 células de código e 28 figuras):

- os 301 arquivos de dados gerados na cópia (Parquets e o modelo da 7A) são idênticos
  byte a byte aos do projeto; os recibos têm o mesmo `output_sha256` e só diferem na
  data de geração e nos hashes que dependem dela;
- todas as conferências do notebook passaram, inclusive IC, AUC, coeficientes, p95,
  p-valor, Holm, correlação entre metades e sorteios da G;
- raw e processed do projeto ficaram inalterados (hash e data de modificação);
- Ruff aprovado.

A 5.1 e a 5.4 terminam com exceção em Madri (14) e Kuala Lumpur (16), que não têm
marcadores; a 5.4 procura a auditoria por volta da 5.3A, que não existe sem
circuito (`KeyError`). O notebook registra a falha e segue, como a CLI. É o mesmo
estado do projeto, que também não tem saída da 5.4 nesses rounds.

A [versão resumida](notebooks/pipeline_walkthrough_summary.ipynb) roda a mesma pipeline
da mesma forma, com menos texto e 13 figuras, sem glossário. Ela acrescenta:

- **exemplos concretos de dados** em cada etapa, inclusive inválidos ou limitados, e
  como cada etapa os trata. Exemplos: uma volta anulada por limite de pista, canais
  congelados de RUS na Austrália, um gap de mais de 1 s numa frenagem de NOR em Spa,
  a âncora mais distante da temporada e uma passagem com dados insuficientes;
- **uma figura de consenso** que mostra os votos dos pilotos em cada fronteira da
  Austrália e o agrupamento resultante dos marcadores;
- **a definição precisa do início da intervenção**, com o cálculo para NOR e PIA na
  T3;
- **as famílias de status das features** (disponível, não se aplica, indisponível e
  comprometida), com o significado e um exemplo de cada.

Executada em 2026-11-17 em cerca de 10 minutos, com os mesmos resultados de reprodução
e preservação.

## Uso por Python

```python
from f1_analysis.collection.pipeline import collect_event
from f1_analysis.collection.session_collector import load_session
from f1_analysis.collection.telemetry_collector import collect_telemetry

# Pipeline completo, com manifesto, sem exportar telemetria por padrão.
result = collect_event(2025, "Monza", "Q")

# Coletores individuais: sessão carregada explicitamente com telemetria.
session = load_session(2024, "Monza", "Q", telemetry=True)
report = collect_telemetry(session, drivers=["HAM", "RUS"])

# Fluxo científico: todas as push laps decididas pelo processed local.
from f1_analysis.collection.push_telemetry_collector import collect_push_telemetry

summary = collect_push_telemetry(2024, 16)
```

Os coletores genéricos individuais registram logs e retornam caminhos/relatório;
o pipeline genérico atualiza seu manifesto. `collect_push_telemetry()` já registra
sua própria tentativa no manifesto. Para configurar terminal e
arquivo ao usar a biblioteca diretamente, chame
`configure_logging(Settings())`, de `f1_analysis.utils.logging` e
`f1_analysis.config.settings`.

O processamento de eventos também pode ser chamado por
`f1_analysis.processing.telemetry.pipeline.process_telemetry_events(2026, 13)`.
Para acelerador, use
`f1_analysis.processing.telemetry.throttle_pipeline.process_throttle_events(2026, 13)`.
Os parâmetros são configurados por `ThrottleParameters`, em `throttle_events.py`.
A direção metodológica atual preserva as amostras e trabalha por eventos;
reamostragem espacial de 5 metros não faz parte da proposta implementada.
