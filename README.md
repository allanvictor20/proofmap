# proofmap

A live map of East Africa that shows the evidence behind every event.

Most dashboards show a dot and expect you to trust it. proofmap answers the
next question: **how do you know?**

## Status

Early. The server collects earthquakes and satellite fire detections, groups
reports and explains its confidence. The map and the news collector are not
built.

## Run it

You need Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate      # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn api.main:app --reload
```

Open http://localhost:8000/events for the data, or http://localhost:8000/docs
to explore the server.

## Test it

```bash
pytest
```

## Folders

| Folder | What it holds |
|---|---|
| `collectors/` | One file per source |
| `core/` | Grouping and confidence rules |
| `api/` | The server |
| `web/` | The map (not started) |
| `docs/` | [Design notes](docs/design.md) and [credits](docs/credits.md) |
