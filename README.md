# proofmap

A live map of East Africa that joins open sources, and shows where each fact comes from.

It brings together the best of World Monitor, ShadowBroker and Osiris, keeps to
one region, and adds the question those leave out: **how do you know?**

## Events, weighed for how sure we are

Choose an event to see who reported it, why we are more or less sure, what else it
could be, and what is missing.

| Source | Shows | How often |
|---|---|---|
| United States Geological Survey | Earthquakes | 5 minutes |
| Two satellites, through NASA | Strong heat, which may be fire | 30 minutes |
| Open-Meteo weather model | Very heavy rain and strong wind at 100 towns | 3 hours |
| World Health Organization | Confirmed outbreaks of disease | 6 hours |
| 12 news feeds | Stories about all of these, and about volcanoes | 15 minutes |

## Layers, shown as the source gives them

A layer downloads only while it is switched on.

| Group | Layers |
|---|---|
| Moving now | Aircraft (airline, private, military, police, government, drones, emergencies), GPS jamming, satellites overhead, ships\*, fishing at sea\* |
| Conflict and politics | Fighting, protests, arrests and troop moves, all news headlines, Telegram channels\*, deaths checked by researchers\* |
| Internet and cyber | Internet cuts, confirmed shutdowns\*, hacking control servers |
| Nature and health | Disaster alerts, air quality, displaced people, lakes and dams |
| Infrastructure | Power stations, military bases, airports, ports and mines, pipelines, undersea cables, data centres, technology hubs |
| Listen and watch | Radio stations, radio receivers, live cameras |
| Countries | An instability score for 12 countries, exchange rates, world prices, space weather |
| Backgrounds | Street map, yesterday’s satellite photo, lights at night, rain seen from space |

\* Needs a free key. Everything else works without one.

**Look up** checks who registered a website, where an internet address is, and
whether a name is on the United States sanctions list.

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

To add a free key, copy `.env.example` to `.env` and fill in the ones you want. Each
line says where to get it. Never commit `.env`.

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
| `layers/` | Everything that is shown but not weighed, and the lookups |
| `api/` | The server |
| `web/` | The page |
| `data/` | Towns, fixed sites in `reference/`, and your local database |
| `tools/` | The source check, the news review, and the scripts that build the lists in `data/` |
| `docs/` | [Design notes](docs/design.md) and [credits](docs/credits.md) |

## Please note

proofmap is an experiment. **Do not use it for emergencies.** It can be late,
incomplete or wrong. Follow your local authorities, and your ministry of health for
anything about disease.

## Licence

[AGPL-3.0](LICENSE), because parts are adapted from World Monitor and ShadowBroker.
You may use, change and sell it. If you share it, or run a changed copy that others
use over a network, you must offer them its source code under the same licence. Some of
the data has stricter rules: see [credits](docs/credits.md).
