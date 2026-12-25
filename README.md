# PhytoRisk

**Phytosanitary and climate risk monitor.** PhytoRisk turns public weather data into decisions a farm can act on: when disease pressure is rising, how large the water deficit is, and which hours are safe to spray.

[Resumo em português](#resumo-em-português)

![PhytoRisk dashboard](docs/screenshot.jpg)

<!-- Demo GIF: save it as docs/demo.gif and add ![Demo](docs/demo.gif) here. -->

## The problem

Fungal diseases such as Asian soybean rust depend on how long leaves stay wet and at what temperature. Spraying at the wrong hour wastes product through drift or evaporation. The weather data needed to judge both is public, but it arrives as raw hourly variables that nobody can read in the field.

PhytoRisk collects that data automatically, computes agronomic indices and explains each alert with the numbers behind it, in Portuguese, English and Spanish.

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

## Running it

No API key is needed. Defaults work as they are; copy `.env.example` to `.env` only to override them.

### Docker

```bash
docker compose up --build
```

Dashboard: <http://localhost:8080>. API docs: <http://localhost:8000/docs>.

### Local development

Requires Python 3.11+ and Node 22+.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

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

## Resumo em português

O **PhytoRisk** monitora risco fitossanitário e climático a partir de dados públicos da Open-Meteo, sem chave de API. Um pipeline ETL coleta 7 dias de histórico e 7 de previsão, trata as séries com Pandas e as grava em SQLite. O motor agronômico calcula molhamento foliar, risco de doença para as 13 culturas de maior valor de produção do Brasil mais o trigo, balanço hídrico, graus-dia e janela de pulverização. O painel em React mostra mapa, gráficos e alertas em português, inglês e espanhol.

Se a Open-Meteo falhar, o painel continua funcionando com o último snapshot salvo e avisa o usuário.

Para rodar: `docker compose up --build` e abra <http://localhost:8080>.

Cada cultura é associada à doença foliar mais dependente de molhamento e temperatura. Os índices são
heurísticas de apoio à decisão, sem calibração em campo, e não substituem um engenheiro agrônomo.

## Data

Weather data by [Open-Meteo](https://open-meteo.com/), licensed under CC BY 4.0. Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
