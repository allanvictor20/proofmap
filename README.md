# proofmap

A live map of East Africa that shows the evidence behind every event.

Most dashboards show a dot and expect you to trust it. proofmap answers the
next question: **how do you know?**

## Status

Early. proofmap collects earthquakes and satellite fire detections, groups
them, and shows each event on a map with its evidence. The news collector is not
built, so no event can rise above low confidence yet.

## Run it

You need Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate      # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn api.main:app --reload
```

Leave that running. In a second terminal, start the map (you need Node.js 22.12
or newer):

```bash
cd web
npm install
npm run dev
```

Open http://localhost:5173. The first fire download is large and can take a
minute. To see the raw data, open http://localhost:8000/events.

## Test it

```bash
pytest
cd web && npm test
```

## Folders

| Folder | What it holds |
|---|---|
| `collectors/` | One file per source |
| `core/` | Grouping, confidence and explanation rules |
| `api/` | The server |
| `web/` | The map and evidence card |
| `docs/` | [Design notes](docs/design.md) and [credits](docs/credits.md) |
