# Credits

## Code

proofmap is AGPL-3.0 because it adapts code from projects under that licence. The code was
translated or rewritten to fit, and changed where it had faults or did not suit this region.

| Part of proofmap | Adapted from | Licence | What we changed |
|---|---|---|---|
| `layers/aircraft.py` | ShadowBroker: `flights.py`, `military.py`, `plane_alert.py` | AGPL-3.0 | Covers this region within the services’ limits, has a second service, uses the full list of country codes, and no longer merges jamming squares on either side of the equator |
| `layers/satellites.py` | ShadowBroker: `satellites.py` | AGPL-3.0 | Matches whole words, so “ISS” is not found in “MISSION”, and allows for the shape of the Earth |
| `layers/internet.py` | ShadowBroker: `infrastructure.py`, `malware.py` | AGPL-3.0 | Asks for each country by name, because the source no longer says which country a region is in, and tells cuts that ended from those still going on |
| `layers/conflict.py` | Osiris: `gdeltEvents.ts` | MIT | Keeps a week in place of 15 minutes, merges articles about one event, and says when only the country is known |
| `layers/ships.py` | ShadowBroker: `ais_stream.py`, `geo.py` | AGPL-3.0 | Listens to this region only |
| `layers/surroundings.py` | ShadowBroker: `kiwisdr_fetcher.py`, `broadcast.py`; World Monitor: `seed-displacement-summary.mjs` | AGPL-3.0 | |
| `layers/headlines.py` | World Monitor: its list of news feeds, `seed-ucdp-events.mjs` | AGPL-3.0 | Places each story on the map |
| `layers/figures.py` | World Monitor: Country Instability Index | AGPL-3.0 | Covers East Africa, with fewer inputs, and gives no score when there is too little news |
| `layers/lookup.py` | Osiris: `whois`, `dns`, `certs`, `ip` and `sanctions` | MIT | Never contacts the site being looked up |

Osiris is Copyright (c) 2026 simplifaisoul and used under the MIT licence:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software
> and associated documentation files (the "Software"), to deal in the Software without restriction,
> including without limitation the rights to use, copy, modify, merge, publish, distribute,
> sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions: The above copyright notice and this
> permission notice shall be included in all copies or substantial portions of the Software.
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
> NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
> NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
> DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
> OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Data that is not free for business use

Check these before charging for proofmap, and replace or license them if needed.

- Aircraft: [adsb.fi](https://adsb.fi) is for personal use only. [adsb.lol](https://adsb.lol) is open data (ODbL)
- Weather and air quality: [Open-Meteo](https://open-meteo.com/) is free for non-commercial use
- Undersea cables: [TeleGeography](https://www.submarinecablemap.com/), for non-commercial use
- Hacking control servers: C2IntelFeeds, CC BY-NC-SA 4.0
- Sanctions: [OpenSanctions](https://www.opensanctions.org/), free for non-commercial use
- World prices: Yahoo Finance, for personal use, with no official public service

## Other data

- Earthquakes: United States Geological Survey. Heat and imagery: NASA FIRMS, GIBS and EONET
- Air quality: Copernicus Atmosphere Monitoring Service (CAMS ENSEMBLE)
- Outbreaks: World Health Organization. Volcanoes: Smithsonian Institution
- Conflict and protest news: the [GDELT Project](https://www.gdeltproject.org/)
- Deaths in conflict: Uppsala Conflict Data Program, CC BY 4.0
- Internet cuts: [IODA](https://ioda.inetintel.cc.gatech.edu/), Georgia Tech. Shutdowns: Cloudflare Radar
- Disasters: [GDACS](https://www.gdacs.org/). Displaced people: [UNHCR](https://www.unhcr.org/refugee-statistics/)
- Satellites: [CelesTrak](https://celestrak.org/). Ships: [aisstream.io](https://aisstream.io/). Fishing: Global Fishing Watch
- Aircraft country codes: Virtual Radar Server. Known aircraft: the plane-alert-db project, through ShadowBroker
- Power stations: World Resources Institute, Global Power Plant Database, CC BY 4.0
- Bases, ports, mines, pipelines, lakes and technology hubs: World Monitor. More bases and the data centres: ShadowBroker
- Airports: [OurAirports](https://ourairports.com/), public domain. Cameras: SkylineWebcams, listed by Osiris
- Radio: [Radio Browser](https://www.radio-browser.info/), KiwiSDR and SatNOGS
- Malware: abuse.ch and ViriBack. Address locations: RIPE NCC
- Exchange rates: [Rates by Exchange Rate API](https://www.exchangerate-api.com)
- Towns: [GeoNames](https://www.geonames.org/), CC BY 4.0, without accents and for East Africa only
- Map: [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors. News: each story links to its publisher

## Ideas

SpiderFoot (one small collector for each source), OpenAleph and FollowTheMoney (facts that carry their source),
OpenCTI (explained conclusions that fade), Ushahidi (one `fetch` for every source) and Taranis AI (grouping news).
