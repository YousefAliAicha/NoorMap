# Noormap

Open-source natural disaster and weather map. One country per instance. Default: **Syria**.

Free data sources only. Fork, change `config.yaml`, and host your own country.

The live application is a Python server. GitHub Pages hosts the project site (this is not the map runtime).

## What it shows

- Wildfires (NASA FIRMS)
- Earthquakes (USGS + EMSC)
- Natural events (NASA EONET)
- Weather, air quality, and dust (Open-Meteo / CAMS)
- Heuristic watches: heat, fire weather, heavy rain, wind
- Arabic (فصحى), Levantine Arabic, and English UI
- Governorate focus, printable brief, citizen reports (local)

## What it is not

Noormap does **not** scientifically predict earthquakes. Quake items are detections after the fact (or near the border). Risk layers are guidance, not an official government warning. Always follow local emergency channels.

## Quick start

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```

Optional: add a free FIRMS key in `.env` from [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/api/map_key/) so the fire layer works.

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000

## Switch country

Edit `config.yaml`:

```yaml
country: Spain
```

Restart. Bounding box, map center, boundary, and filters follow the new country. Catalog: [`data/countries.json`](data/countries.json). Region packs: [`data/regions/`](data/regions/).

## Configuration

| File / env | Purpose |
|---|---|
| `config.yaml` | Country, neighbor buffer, refresh intervals, alert thresholds |
| `.env` | `FIRMS_MAP_KEY` (gitignored) |
| `data/regions/<ISO>.json` | Governorates / ADM1 labels and centers |
| `data/regions/polygons/` | Optional polygons for region scope |

## API

| Endpoint | Description |
|---|---|
| `GET /api/config` | Country, bbox, languages, refresh times |
| `GET /api/boundary` | Country boundary GeoJSON |
| `GET /api/regions` | Region polygons or centers |
| `GET /api/hazards?types=fire,quake,event&hours=48` | Hazard GeoJSON |
| `GET /api/weather` | Current + forecast grid |
| `GET /api/risk` | Heuristic risk layer |
| `GET /api/alerts` | Active alerts |
| `GET /api/brief` | Situation brief |
| `GET /api/alert-history` | Recent alert history |
| `GET /api/sources` | Source health |
| `GET /api/brief-archive` | Archived daily briefs |
| `POST /api/reports` | Citizen report |
| `GET /health` | Process health |

Optional query: `?region=<id>` on hazards, alerts, brief, and weather.

## Deploy

The map needs a Python host (not GitHub Pages). Docker:

```bash
docker build -t noormap .
docker run --rm -p 8000:8000 -e FIRMS_MAP_KEY=your_key noormap
```

Also included: [`Procfile`](Procfile), [`render.yaml`](render.yaml), [`railway.toml`](railway.toml). Set `FIRMS_MAP_KEY` in the host environment. Free hosts may sleep; SQLite cache keeps the last snapshot.

## Layout

```
backend/app/     API, ingest, risk, scheduler
frontend/        Map UI
data/            Country catalog and region packs
docs/            Project site (GitHub Pages)
config.yaml      Country and thresholds
```

## License

MIT — see [LICENSE](LICENSE).

Data: NASA EONET, NASA FIRMS, USGS, EMSC, Open-Meteo/CAMS, OpenStreetMap.
