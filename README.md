# PhytoRisk

**Phytosanitary and climate risk monitor.** PhytoRisk turns public weather data into decisions a farm can act on: when disease pressure is rising, how large the water deficit is, and which hours are safe to spray.

[Versão em português](#versão-em-português)

![PhytoRisk dashboard](docs/screenshot.jpg)

<!-- Demo GIF: save it as docs/demo.gif and add ![Demo](docs/demo.gif) here. -->

## Why this project exists

The diseases that decide a harvest are driven by the weather, not by the calendar. Asian soybean
rust, rice blast, black Sigatoka and late blight do not start on a fixed date: they start when
leaves stay wet long enough, at the right temperature, for a spore to germinate. Most spraying is
still scheduled by the calendar anyway, which means fungicide goes out before the pathogen ever
needed it, or days after the infection already happened — money spent either way, and a harvest
lost in the second case. The same blindness shows up at the moment of application: too much wind
carries the product into the neighbour's field, and air too dry evaporates the droplets before
they reach the leaf. The weather data that would settle both decisions is published hourly, for
free, for any coordinate on Earth. It simply arrives as thousands of raw numbers that nobody can
read while standing in a field.

PhytoRisk exists to close that gap, and to do it with data anyone can get. It pulls the public
hourly series for any point, derives the variables that actually drive infection — leaf wetness
duration, Delta T, water balance, accumulated heat — and turns them into four things a grower can
act on: a risk score for the crop's main foliar disease, a 14-day curve spanning history and
forecast, an hour-by-hour spraying window for the next 48 hours, and a short list of alerts that
each show the numbers behind them. It covers Brazil's thirteen highest-value crops, speaks
Portuguese, English and Spanish, needs no API key or paid subscription, and keeps answering from
its last saved snapshot when the upstream service goes down. Seen as engineering rather than
agronomy, it is a complete and honest data path: ingestion with retries and a run log, cleaning
and feature engineering in Pandas, persistence, a typed API and a dashboard — every step covered
by tests.

## Architecture

```mermaid
flowchart LR
    OM["Open-Meteo API<br/>forecast + geocoding"]
    subgraph ETL["ETL pipeline (async Python)"]
        E["Extract<br/>httpx, retry, timeout"] --> T["Transform<br/>Pandas: clean, enrich, aggregate"] --> L["Load<br/>idempotent upsert, run log"]
    end
    S["APScheduler<br/>periodic job"]
    DB[("SQLite<br/>hourly, daily, etl_runs")]
    M["Agronomic engine<br/>Pandas / NumPy"]
    API["FastAPI<br/>Pydantic v2"]
    UI["React dashboard<br/>Recharts, Leaflet, i18next"]

    OM --> E
    S -.triggers.-> E
    L --> DB --> M --> API --> UI
    UI -.manual sync.-> API
    API -.triggers.-> E
```

### Design decisions

- **Resilience first.** Transient failures are retried with exponential backoff. If Open-Meteo stays down, the API serves the last SQLite snapshot with `is_stale: true` and the dashboard shows a banner. Every run, failed or not, is logged with latency and row counts.
- **Smart cache.** Snapshots younger than 30 minutes are served from SQLite. A per-location lock makes concurrent requests share one download.
- **Data quality is explicit.** Out-of-range values become null, gaps of up to 3 hours are filled, and longer gaps are dropped and counted.
- **Crop-independent storage.** Only weather and wetness are stored. Risk and GDD are computed on read, so switching crops needs no new download.
- **Language-neutral API.** Alerts travel as a code plus parameters and the frontend translates them. The build fails if the three locale files drift apart.

## Models

Every threshold is a field of a dataclass in [`agronomy_models.py`](backend/app/services/agronomy_models.py).

| Index | Formula |
|---|---|
| **Leaf wetness (LWD)** | An hour is wet when `RH >= 90%`, or `T - Td <= 2.0 °C`, or `rain > 0.1 mm` |
| **Disease risk (0-100)** | `100 × f(T) × g(W)` for each wet period; the day takes its worst hour |
| `f(T)` | 1 inside the optimum temperature range, falling linearly to 0 at the limits |
| `g(W)` | `clip((W - Wmin) / (Wopt - Wmin), 0, 1)`, with `W` in consecutive wet hours |
| **Water balance** | `Σ (rain - ET0)`, using FAO reference evapotranspiration |
| **Delta T** | `T - Tw`, with wet-bulb temperature from Stull (2011) |
| **GDD** | `Σ max(0, (Tmax + Tmin) / 2 - Tbase)` |

Risk levels: Low below 25, Moderate from 25, High from 50, Critical from 75.

| Crop | Disease | Optimum T | T limits | Wmin / Wopt | Tbase |
|---|---|---|---|---|---|
| Soybean | Asian rust (*Phakopsora pachyrhizi*) | 18-26 °C | 10-32 °C | 6 / 12 h | 10 °C |
| Corn | Northern leaf blight (*Exserohilum turcicum*) | 18-27 °C | 10-33 °C | 6 / 12 h | 10 °C |
| Sugarcane | Orange rust (*Puccinia kuehnii*) | 20-25 °C | 12-32 °C | 8 / 14 h | 18 °C |
| Coffee | Leaf rust / Cercospora (*Hemileia vastatrix*) | 18-24 °C | 12-30 °C | 6 / 14 h ×0.5 by day | 10.5 °C |
| Cotton | Ramularia leaf spot (*Ramularia areola*) | 25-30 °C | 12-35 °C | 8 / 16 h | 15 °C |
| Orange | Citrus black spot (*Phyllosticta citricarpa*) | 24-29 °C | 15-35 °C | 10 / 18 h | 13 °C |
| Rice | Blast (*Pyricularia oryzae*) | 24-28 °C | 12-33 °C | 8 / 14 h | 10 °C |
| Cassava | Brown leaf spot (*Cercosporidium henningsii*) | 22-28 °C | 14-35 °C | 8 / 16 h | 13 °C |
| Banana | Black Sigatoka (*Pseudocercospora fijiensis*) | 25-28 °C | 15-35 °C | 8 / 16 h | 14 °C |
| Tobacco | Blue mould (*Peronospora tabacina*) | 15-23 °C | 5-30 °C | 6 / 12 h ×0.6 by day | 10 °C |
| Cocoa | Witches' broom (*Moniliophthora perniciosa*) | 23-27 °C | 15-32 °C | 8 / 16 h ×0.7 by day | 18 °C |
| Tomato | Late blight (*Phytophthora infestans*) | 15-23 °C | 5-28 °C | 6 / 10 h | 10 °C |
| Common bean | White mould (*Sclerotinia sclerotiorum*) | 13-24 °C | 5-30 °C | 8 / 16 h | 10 °C |
| Wheat | Leaf spot / Alternaria (*Drechslera tritici-repentis*) | 20-28 °C | 10-35 °C | 8 / 18 h | 5 °C |

| Spraying | Wind | Delta T | Rain |
|---|---|---|---|
| Ideal | 3-10 km/h | 2-8 °C | none |
| Unsuitable | under 1 or over 15 km/h | under 1 or over 10 °C | over 0.1 mm |
| Caution | anything else | anything else | |

> **Limits of the models.** The indices are heuristics for decision support. Each crop is paired
> with the foliar disease whose infection depends most directly on leaf wetness and temperature;
> other diseases, pests and the crop's growth stage are not modelled. The ranges come from
> published literature per pathogen, but the limits, wetness ramps and alert cut-offs have **not**
> been calibrated against field trials, so tune them with local scouting data before trusting them. The water balance uses ET0 without a crop coefficient. Nothing here replaces an agronomist.

## Running it on your own machine

Everything here is free. There is no API key to request, no account to create and no paid
service: the app talks only to Open-Meteo's public endpoints.

### 1. Get the code

```bash
git clone https://github.com/LucasCoutoDuarte/PhytoRisk.git
cd PhytoRisk
```

No Git? On the GitHub page use **Code → Download ZIP**, unpack it, and open a terminal in the
unpacked folder.

### 2. Start it, one of two ways

#### Option A — Docker (one command)

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) running.

```bash
docker compose up --build
```

The first build downloads the images and takes a few minutes; later starts take seconds. Then
open the dashboard at <http://localhost:8080>, and the interactive API docs at
<http://localhost:8000/docs>.

To stop it, press `Ctrl+C` and run `docker compose down`. Adding `-v` also deletes the collected
weather data.

#### Option B — run the two parts yourself

Needs **Python 3.11 or newer** and **Node 22.12 or newer** (Node 20.19+ also works); check with
`python --version` and `node -v`. You will need two terminals, one for each part, both left
running.

Terminal 1, the API — on Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Terminal 1, the API — on macOS or Linux:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Terminal 2, the dashboard (same commands on every system):

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dashboard forwards its API calls to the backend on port 8000,
so keep both terminals open.

### 3. Check that it works

The first collection starts on its own when the API boots and takes a few seconds per preset.
Once it finishes, the header shows **Pipeline healthy** and how long ago it ran. Click
**Soybean, Sorriso** and the KPI cards, the charts and the spraying grid fill in. The **Sync**
button forces a fresh collection at any time.

The collected data lives in `backend/data/phytorisk.db` (in the `phytorisk-data` volume under
Docker). Deleting it costs nothing: the next run rebuilds it from Open-Meteo.

### 4. Optional settings

Copy `.env.example` to `.env` in the project root and edit what you want; every value already has
a working default, so the file is optional. It controls the collection interval, the cache
lifetime, the forecast window and the HTTP timeouts.

### Troubleshooting

| What you see | What to do |
|---|---|
| Dashboard says it cannot reach the PhytoRisk API | The backend terminal is not running, or it stopped with an error. Start it again and reload the page. |
| `address already in use`, or the port is busy | Something else holds 8000, 5173 or 8080. Close it, or move the API: `uvicorn app.main:app --port 8010`. Then point the dashboard at the new port — PowerShell: `$env:API_PROXY_TARGET="http://localhost:8010"; npm run dev`; macOS or Linux: `API_PROXY_TARGET=http://localhost:8010 npm run dev`. |
| Alerts and charts stay empty, "no saved data for this point" | Your machine could not reach `api.open-meteo.com` — look for a proxy, a VPN or a company firewall. Test it with `curl "https://api.open-meteo.com/v1/forecast?latitude=0&longitude=0&hourly=temperature_2m"`, keeping the quotes. |
| PowerShell refuses to run `Activate.ps1` | Run `Set-ExecutionPolicy -Scope Process RemoteSigned` in that terminal first, or use `.venv\Scripts\activate.bat` from `cmd`. |
| `npm install` fails | Usually a Node older than 22.12. Check with `node -v` and update it. |
| The map is blank | The tiles come from OpenStreetMap's public servers and need internet access. Everything else works offline once data has been collected. |

### Tests

```bash
cd backend && pytest             # Open-Meteo is mocked, no network needed
cd frontend && npm run build     # locale parity, type check and production build
```

### Triggering the ETL by hand

Use the **Sync** button, or call the API:

```bash
# One location
curl -X POST http://localhost:8000/api/v1/etl/sync \
  -H "Content-Type: application/json" \
  -d '{"latitude": -12.545, "longitude": -55.711}'

# Presets and recently viewed locations
curl -X POST http://localhost:8000/api/v1/etl/sync
```

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/risk?lat=&lon=&crop=` | KPIs, 14-day series, 48 h spraying grid and alerts |
| `GET /api/v1/locations/search?q=&lang=` | City search |
| `GET /api/v1/locations/presets` | Presets with today's risk |
| `POST /api/v1/etl/sync` | Force a refresh |
| `GET /api/v1/etl/status` | Pipeline health, success rate and next run |
| `GET /api/v1/export?lat=&lon=&crop=&format=csv\|json` | Processed daily dataset |
| `GET /api/v1/health` | Liveness and database check |

`crop` is any id from the table above: `soybean`, `corn`, `sugarcane`, `coffee`, `cotton`,
`orange`, `rice`, `cassava`, `banana`, `tobacco`, `cocoa`, `tomato`, `bean` or `wheat`.

## Project structure

```
backend/
  app/core/       settings, SQLite engine and tables
  app/etl/        extractor, transformer, loader, pipeline, scheduler
  app/services/   agronomic models, dashboard assembly, presets
  app/routes/     HTTP endpoints
  tests/          ETL, formulas, edge cases and API
frontend/
  src/components/ map, KPI cards, charts, spraying grid, alerts, table
  src/hooks/      data loading and locale-aware formatting
  src/locales/    pt, en, es
```

## Known limitations

- Run a single API worker: the scheduler and the cache locks live inside the process.
- There is no authentication or rate limiting. Add both before exposing the API publicly.
- Map tiles come from OpenStreetMap's public server, whose usage policy does not cover heavy traffic.

## Versão em português

### Por que este projeto existe

As doenças que decidem uma safra são governadas pelo clima, não pelo calendário. Ferrugem
asiática, brusone, sigatoka negra e requeima não começam numa data fixa: começam quando a folha
fica molhada tempo suficiente, na temperatura certa, para o esporo germinar. Mesmo assim, boa
parte das pulverizações continua marcada no calendário, o que significa fungicida aplicado antes
de o patógeno exigir, ou dias depois de a infecção já ter acontecido — dinheiro gasto nos dois
casos, e lavoura perdida no segundo. A mesma falta de informação aparece na hora da aplicação:
vento demais leva o produto para o vizinho, e ar seco demais evapora a gota antes que ela chegue
à folha. Os dados meteorológicos que resolveriam as duas decisões são publicados de hora em hora,
de graça, para qualquer coordenada do planeta. Só que chegam como milhares de números crus, que
ninguém consegue ler em pé no talhão.

O PhytoRisk existe para fechar essa lacuna usando dados que qualquer pessoa consegue obter. Ele
busca a série horária pública de qualquer ponto, calcula as variáveis que de fato governam a
infecção — duração do molhamento foliar, Delta T, balanço hídrico, graus-dia acumulados — e as
transforma em quatro coisas acionáveis: um índice de risco para a principal doença foliar da
cultura, uma curva de 14 dias unindo histórico e previsão, uma grade hora a hora da janela de
pulverização das próximas 48 horas e uma lista curta de alertas que mostram os números por trás
de cada um. Cobre as treze culturas de maior valor de produção do Brasil, fala português, inglês
e espanhol, dispensa chave de API ou assinatura, e continua respondendo com o último snapshot
salvo quando a fonte externa cai. Visto como engenharia, e não como agronomia, é um caminho de
dados completo e honesto: ingestão com retentativas e log de execução, limpeza e enriquecimento
em Pandas, persistência, uma API tipada e um painel — cada etapa coberta por testes.

### Como rodar no seu computador

Não é preciso chave de API, conta nem serviço pago. Baixe o projeto e escolha um dos dois
caminhos; os detalhes, inclusive a solução de problemas, estão em
[Running it on your own machine](#running-it-on-your-own-machine).

```bash
git clone https://github.com/LucasCoutoDuarte/PhytoRisk.git
cd PhytoRisk
```

**Com Docker**, basta um comando, e o painel abre em <http://localhost:8080>:

```bash
docker compose up --build
```

**Sem Docker**, são dois terminais, com Python 3.11+ e Node 22.12+. No primeiro, a API:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

No segundo, o painel, que abre em <http://localhost:5173>:

```bash
cd frontend
npm install
npm run dev
```

No macOS ou no Linux, troque as três primeiras linhas do bloco da API por `cd backend`,
`python3 -m venv .venv` e `source .venv/bin/activate`.

A primeira coleta começa sozinha quando a API sobe. Quando o cabeçalho mostrar **Pipeline
saudável**, clique em **Soja, Sorriso** e o painel se preenche. Se algo não subir, a tabela de
[Troubleshooting](#troubleshooting) lista os tropeços mais comuns.

### Ressalvas

Cada cultura é associada à doença foliar mais dependente de molhamento e temperatura; outras
doenças, pragas e o estádio da cultura não são modelados. Os índices são heurísticas de apoio à
decisão, sem calibração em campo, e não substituem um engenheiro agrônomo.

## Data

Weather data by [Open-Meteo](https://open-meteo.com/), licensed under CC BY 4.0. Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
