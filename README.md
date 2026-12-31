# proofmap

A live map of East Africa that shows the evidence behind every event.

Most dashboards show a dot and expect you to trust it. proofmap answers the
next question: **how do you know?** Choose any event to see who reported it, how
sure we are and why, what else it could be, and what is missing.

## What it watches

| Source | Shows | How often |
|---|---|---|
| United States Geological Survey | Earthquakes | 5 minutes |
| Two satellites, through NASA | Strong heat, which may be fire | 30 minutes |
| Open-Meteo weather model | Very heavy rain and strong wind at 100 towns, clues for floods, landslides and storms | 3 hours |
| World Health Organization | Confirmed outbreaks of disease | 6 hours |
| 12 news feeds | Stories about all of these, and about volcanoes | 15 minutes |

No keys or accounts are needed.

## Run it

You need Python 3.10 or newer, and Node.js 22.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate      # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Open http://localhost:8000. The first start takes longer, because it builds the
map and downloads a large fire file.

To check that every live source works:

```bash
python -m tools.check_sources
```

To see how the news reader judged today's headlines:

```bash
python -m tools.review_news
```

## Change it

For instant updates while you edit the map, run these in two terminals, then
open http://localhost:5173:

```bash
uvicorn api.main:app --reload
cd web && npm install && npm run dev
```

Run the tests before you commit:

```bash
pytest
cd web && npm test
```

## Folders

| Folder | What it holds |
|---|---|
| `collectors/` | One file per source |
| `core/` | Places, storage, grouping, confidence and explanations |
| `api/` | The server |
| `web/` | The map and evidence card |
| `data/` | The list of towns, and your local database |
| `tools/` | The source check, the news review, and the script that builds the list of towns |
| `docs/` | [Design notes](docs/design.md) and [credits](docs/credits.md) |

## Please note

proofmap is an experiment. **Do not use it for emergencies.** It can be late,
incomplete or wrong. Follow your local authorities, and your ministry of health for
anything about disease.
