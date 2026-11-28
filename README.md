# Padrões de pilotagem na Fórmula 1

Este projeto compara a pilotagem de companheiros de equipe da Fórmula 1 usando a
telemetria pública das sessões de classificação de 2026. Em cada passagem por um
complexo de curvas, ele mede três coisas:
- quando o piloto começa a intervir, freando ou aliviando o acelerador;
- por quanto tempo freia;
- quanto tempo leva para voltar ao acelerador pleno.

Depois, os complexos são agrupados por velocidade e os dois pilotos de cada equipe são
comparados nos mesmos trechos.

O projeto é o Trabalho de Conclusão de Curso (TCC) de Ciência da Computação.

## Como funciona

A pipeline trabalha nas amostras originais da telemetria, sem interpolação. Como cada
evento acontece entre duas amostras, o instante dele é registrado como um intervalo,
com limites mínimo e máximo. Medidas que não se aplicam ou não podem ser obtidas
recebem um status explícito, em vez de virarem zero ou vazio.

| Etapa | Script | Resultado |
| --- | --- | --- |
| Coleta | `collect_data.py`, `collect_push_telemetry.py` | `data/raw/`: sessão, voltas, circuito e telemetria das voltas lançadas |
| Voltas lançadas | `process_qualifying.py` | `laps/`: validade, pista seca, segmento e voltas até 102% do melhor tempo do piloto no segmento |
| 4.1 Freio | `process_telemetry_events.py` | `events/`: frenagens, com limites temporais |
| 4.2 Acelerador | `process_throttle_events.py` | `events/`: reduções e retomadas do acelerador |
| 5.1 Marcadores | `map_corner_anchors.py` | `corner_mapping/`: passagem por cada marcador de curva |
| 5.2 Mínimos | `process_speed_minima.py` | `speed_minima/`: mínimos locais de velocidade |
| 5.3A Complexos | `process_corner_complexes.py` | `corner_complexes/`: curvas agrupadas por consenso entre os pilotos |
| 5.3B Passagens | `process_complex_regions.py` | `complex_regions/`: uma passagem por volta e complexo |
| 5.4 Associação | `process_complex_associations.py` | `complex_associations/`: eventos e mínimos de cada passagem |
| 6 Medidas | `process_driving_features.py` | `driving_features/`: oito medidas por passagem |
| 7A Categorias | `train_corner_categories.py` | `corner_categories/`: cinco faixas de velocidade, com K-Means |
| 7B Companheiros | `compare_teammates.py` | `teammate_comparison/`: diferenças pareadas, classificador e análises de robustez |

Os resultados das etapas 4.1 a 7B ficam em subpastas de `data/processed/`. Cada etapa
grava um `processing.json` com os parâmetros e os hashes das entradas e saídas. Ao
reexecutar, uma etapa cujas entradas não mudaram é pulada; `--force` regenera.

## Instalação

Requer Python 3.12.

**Windows, com as versões exatas usadas nas execuções verificadas:**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.venv\Scripts\python.exe -m pip install -e . --no-deps
```

**Outros sistemas,** com as faixas de versão do `pyproject.toml`:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,notebooks,ml]"
```

Os extras são:
- `ml`: scikit-learn, para as etapas 7A e 7B;
- `notebooks`: Matplotlib e ipykernel;
- `dev`: Ruff.

## Credenciais (só para a coleta)

Os dados de 2026 exigem login com uma assinatura F1 TV Access ou superior, recurso que
o FastF1 suporta desde a versão 3.9. Copie `.env.example` para `.env.local` e preencha `F1_USERNAME` e
`F1_PASSWORD`. O `.env.local` é ignorado pelo Git. Depois, faça o login:

```bash
python scripts/authenticate_f1.py
```

O processamento e os notebooks usam apenas arquivos locais e não precisam de login.
Se a coleta falhar mesmo com o token válido, desligue VPN ou proxy: o servidor de dados
da F1 pode bloquear o IP de saída.

## Execução

Para processar a temporada inteira do zero, rode na raiz do projeto, nesta ordem:

```bash
python scripts/collect_data.py --season 2026 --all --session Q
python scripts/process_qualifying.py --season 2026 --all
python scripts/collect_push_telemetry.py --season 2026 --all
python scripts/process_telemetry_events.py --season 2026 --all
python scripts/process_throttle_events.py --season 2026 --all
python scripts/map_corner_anchors.py --season 2026 --all
python scripts/process_speed_minima.py --season 2026 --all
python scripts/process_corner_complexes.py --season 2026 --all
python scripts/process_complex_regions.py --season 2026 --all
python scripts/process_complex_associations.py --season 2026 --all
python scripts/process_driving_features.py --season 2026 --all
python scripts/train_corner_categories.py --season 2026
python scripts/compare_teammates.py --season 2026
```

- **Um round só:** as etapas até a 6 aceitam `--round N` no lugar de `--all`. A 7A e a
  7B sempre usam a temporada inteira.
- **Falhas:** a falha de um round é registrada no log, e os demais seguem.
- **Rounds que não chegam à análise:**
  - sem marcadores de curva na fonte de dados (Madri e Kuala Lumpur, em 2026), param na
    etapa 5.1;
  - em pista molhada (São Paulo), não têm voltas lançadas.

## Dados

A pasta `data/` é ignorada pelo Git e não é distribuída: os dados vêm do serviço de
cronometragem da F1, pelo FastF1, e exigem a assinatura. A organização é esta:

```text
data/raw/{sessions,laps,telemetry,circuits}/season=2026/round=N/...
data/raw/manifest.json            # registro das coletas
data/processed/<etapa>/season=2026/...
```

## Reprodutibilidade

- O processamento nunca altera `data/raw`. Cada etapa grava só na sua pasta de
  `data/processed`.
- Os sorteios aleatórios usam sementes fixas. Na 7B, os resultados são os mesmos com 1
  ou 16 processos.
- Uma reexecução completa a partir de `data/raw` reproduziu byte a byte os 301 arquivos
  de dados (Parquets e o modelo da 7A), com os mesmos dados, código, parâmetros e
  versões do `requirements-lock.txt`.
- A coleta não entra nessa reprodução, porque depende de credenciais e do serviço de
  dados.

## Notebooks

| Notebook | Conteúdo |
| --- | --- |
| `notebooks/full_pipeline_walkthrough.ipynb` | Roda a pipeline inteira numa cópia temporária de `data/raw`, passo a passo, com explicações, figuras e glossário |
| `notebooks/pipeline_walkthrough_summary.ipynb` | Versão resumida, com exemplos de dados válidos e inválidos |
| `notebooks/step_*.ipynb` | Validação de cada etapa, da 5.3A à 7B, com dados reais |
| `notebooks/season_2026/` | Cobertura da temporada e teste do K-Means com todos os circuitos |
| `notebooks/australia_2026/`, `monza_2026/`, `brasil_2026/` | Inspeções de eventos individuais |

Os notebooks só leem os dados. Os dois *walkthroughs* trabalham numa cópia temporária
e não alteram o projeto.

## Resultados (classificação de 2026)

- **Dados analisados:**
  - 17 circuitos, 1.567 voltas lançadas e 17.054 passagens por 189 complexos de curvas;
  - cinco faixas de velocidade, com limites em cerca de 109, 160, 219 e 273 km/h.
- **Classificador:** em 10 dos 11 pares de companheiros, a regressão logística distingue
  os dois pilotos acima do acaso. Ela é validada deixando uma etapa de fora, e o
  resultado vale após a correção de Holm, com AUC de 0,605 a 0,777. ALO–STR é o único
  par indistinguível (AUC de 0,534).
- **Diferenças pareadas:** no conjunto das categorias, as que têm intervalo de
  confiança de 95% sem o zero vão de 0,04 a 0,37 s em valor absoluto (de 0,08 a 0,17 s
  nos pares NOR–PIA, RUS–ANT e HAM–LEC). São menores que a largura mediana do intervalo
  de incerteza temporal de cada medição naquela variável (0,28 a 0,64 s), mas podem
  ser identificadas estatisticamente quando se agregam observações de muitos complexos.
- **Interpretação:** os resultados são associativos; acerto do carro, pneus e evolução
  da pista não são controlados.

## Limitações

- A telemetria pública tem limites: intervalos irregulares entre amostras, freio
  registrado só como acionado ou não, e canais que congelam em alguns circuitos.
- A análise cobre apenas as classificações de 2026.
- O limiar de 102% para as voltas lançadas foi adotado, e não otimizado.
- As comparações mostram em que os companheiros diferem, mas não explicam por quê.

## Estrutura

```text
scripts/            # um comando por etapa
src/f1_analysis/
├── collection/     # coleta pelo FastF1, autenticação e manifesto
├── processing/     # voltas, eventos, curvas, passagens e medidas (etapas 4 a 6)
├── ml/             # categorias de curva (7A) e comparação entre companheiros (7B)
├── config/
└── utils/
notebooks/
pyproject.toml
requirements-lock.txt
```
