"""Figures that have no place on a map: money, prices, space weather, and a score for each country.

Ideas from World Monitor (AGPL-3.0). Its Country Instability Index leaves out most of
East Africa. The formula here follows its published method, but with fewer inputs.
"""

import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from defusedxml import ElementTree

from collectors.base import download
from layers.base import UTC, Layer
from layers.conflict import WHAT, Gdelt
from layers.countries import COUNTRIES, Country

CURRENCIES = {"UGX": "Ugandan shilling", "KES": "Kenyan shilling", "TZS": "Tanzanian shilling", "RWF": "Rwandan franc",
              "BIF": "Burundian franc", "SSP": "South Sudanese pound", "ETB": "Ethiopian birr", "SOS": "Somali shilling",
              "DJF": "Djiboutian franc", "SDG": "Sudanese pound", "CDF": "Congolese franc"}
PRICES = {"KC=F": ("Coffee (arabica)", "US cents a pound"), "GC=F": ("Gold", "US dollars an ounce"),
          "BZ=F": ("Crude oil (Brent)", "US dollars a barrel"), "CT=F": ("Cotton", "US cents a pound"),
          "SB=F": ("Sugar", "US cents a pound"), "ZC=F": ("Maize", "US cents a bushel"),
          "ZW=F": ("Wheat", "US cents a bushel")}


class FigureLayer(Layer):
    """Rows for a table. They have no latitude, so they never reach the map."""

    group = "Figures"


class CurrencyLayer(FigureLayer):
    name, title, source = "currencies", "Money for one US dollar", "exchangerate-api.com"
    refresh_every = timedelta(hours=6)

    def fetch(self) -> list[dict]:
        answer = download("https://open.er-api.com/v6/latest/USD").json()
        self.looked_at = f"rates of {answer.get('time_last_update_utc', '')[:16]}"
        return [{"name": name, "value": answer["rates"][code], "unit": code, "change": None}
                for code, name in CURRENCIES.items() if code in answer["rates"]]


class PriceLayer(FigureLayer):
    name, title, source = "prices", "World prices that matter here", "Yahoo Finance"
    refresh_every = timedelta(minutes=30)
    pause = 2  # seconds: Yahoo turns away anyone who asks quickly

    def __init__(self) -> None:
        super().__init__()
        self.rows: dict[str, dict] = {}

    def fetch(self) -> list[dict]:
        missing, failure = [], None
        for symbol, (name, unit) in PRICES.items():
            time.sleep(self.pause)
            try:
                chart = download(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                                 params={"range": "5d", "interval": "1d"}).json()["chart"]["result"][0]
                closes = [c for c in chart["indicators"]["quote"][0]["close"] if c is not None]
                price = chart["meta"]["regularMarketPrice"]
                before = closes[-2] if len(closes) > 1 else None
                self.rows[symbol] = {"name": name, "value": round(price, 2), "unit": unit,
                                     "change": round(100 * (price / before - 1), 1) if before else None}
            except Exception as error:
                missing.append(name)
                failure = error
        if len(missing) == len(PRICES):
            raise failure
        self.refresh_every = timedelta(minutes=5 if missing else 30)
        self.looked_at = f"{len(PRICES) - len(missing)} of {len(PRICES)} prices"
        if missing:
            self.partial = f"no new price for {', '.join(missing)} ({failure})"[:300]
        return [self.rows[symbol] for symbol in PRICES if symbol in self.rows]


class SpaceWeatherLayer(FigureLayer):
    name, title, source = "space_weather", "Space weather", "NOAA"
    about = "A storm on the Sun can upset GPS and radio near the equator."
    refresh_every = timedelta(minutes=15)

    def fetch(self) -> list[dict]:
        newest = download("https://services.swpc.noaa.gov/json/planetary_k_index_1m.json").json()[-1]
        level = float(newest["estimated_kp"])
        words = "quiet" if level < 4 else "unsettled" if level < 5 else "a storm" if level < 7 else "a strong storm"
        return [{"name": "Magnetic activity, from 0 to 9", "value": round(level, 1), "unit": words, "change": None}]


def read_advice(xml: bytes) -> dict[str, int]:
    """How risky the United States tells its travellers each country is, from 1 to 4."""
    levels = {}
    for item in ElementTree.fromstring(xml).iter("item"):
        title = item.findtext("title") or ""
        text = " ".join([title, *(c.text or "" for c in item.iter("category"))])
        level = re.search(r"Level (\d)", text)
        if not level:
            continue
        place = title.split(" - ")[0].lower()
        for country in COUNTRIES:
            short = "congo" if country.iso2 == "CD" else country.name.lower()
            if country.iso2 == "CD" and "democratic" not in place:
                continue
            if re.search(rf"\b{short}\b", place) and not (country.iso2 == "SD" and "south" in place):
                levels[country.name] = int(level[1])
    return levels


def scaled(share: float, floor: float, ceiling: float) -> float:
    """0 at the level every country has, and 100 at the level of a country at war."""
    return max(0.0, min(1.0, (share - floor) / (ceiling - floor))) * 100


LEAST_ARTICLES = 200  # with fewer, one story can swing the score


def week_of_news(gdelt: Gdelt, country: Country) -> dict[str, int]:
    """How many articles in the last week were about each kind of trouble."""
    total, links = 0, {"conflict": set(), "protests": set(), "crackdown": set()}
    for file in (gdelt.files or {}).values():
        total += file["totals"].get(country.fips, 0)
        for row in file["rows"]:
            if row[3] == country.fips and WHAT[row[1]] in links:
                links[WHAT[row[1]]].add(row[9])
    return {"all": total, **{kind: len(found) for kind, found in links.items()}}


def score(news: dict[str, int], advice: int | None, cut: int) -> dict:
    """40% how risky a country usually is, and 60% what is happening this week.

    The shares that count as calm and as war are World Monitor's, which it set by
    replaying a month of news. The rest are our own choices. Treat it as an opinion.
    """
    enough = news["all"] >= LEAST_ARTICLES
    share = {kind: news[kind] / news["all"] if news["all"] else 0 for kind in ("conflict", "protests", "crackdown")}
    parts = {
        "fighting": scaled(share["conflict"], 0.14, 0.40) if enough else None,
        "protest": scaled(share["protests"], 0.02, 0.08) if enough else None,
        "crackdown": scaled(share["crackdown"], 0.06, 0.20) if enough else None,
        "internet": float(min(100, cut)),
    }
    weights = {"fighting": 0.40, "protest": 0.25, "crackdown": 0.20, "internet": 0.15}
    usual = {1: 10, 2: 35, 3: 65, 4: 90}.get(advice)
    if not enough or usual is None:
        return {"score": None, "parts": parts, "usual": usual}
    week = sum(parts[name] * weight for name, weight in weights.items())
    return {"score": round(0.4 * usual + 0.6 * week), "parts": parts, "usual": usual}


class CountryLayer(FigureLayer):
    name, title, source = "countries", "Instability score", "GDELT, the US State Department and IODA"
    about = ("From 0, calm, to 100, war. 40% is how risky the country usually is, and 60% is this week’s news and internet "
             "cuts. The weights are a judgement, not a measurement, and quiet newspapers can hide trouble. Choose a country to see its parts.")
    refresh_every = timedelta(minutes=15)

    def __init__(self, gdelt: Gdelt, internet: Layer) -> None:
        super().__init__()
        self.gdelt, self.internet = gdelt, internet
        self._advice: dict[str, int] = {}
        self._advice_at: datetime | None = None

    def fetch(self) -> list[dict]:
        now = datetime.now(UTC)
        missing = []

        def get_advice() -> None:
            if self._advice_at is None or now - self._advice_at > timedelta(hours=12):
                self._advice = read_advice(download("https://travel.state.gov/_res/rss/TAsTWs.xml").content)
                self._advice_at = now

        jobs = {"news": self.gdelt.look, "travel advice": get_advice,
                "internet cuts": lambda: self.internet.refresh_if_due(wait=True)}
        with ThreadPoolExecutor(3) as pool:
            waiting = {name: pool.submit(job) for name, job in jobs.items()}
            for name, job in waiting.items():
                if job.exception():
                    missing.append(name)
        if "news" in missing and not self.gdelt.files:
            raise waiting["news"].exception()
        rows = []
        for country in COUNTRIES:
            cuts = [int(item["details"]["Biggest drop"].rstrip("%")) for item in self.internet.current()
                    if item["details"]["Country"] == country.name and item["subtype"] == "ongoing"]
            news = week_of_news(self.gdelt, country)
            result = score(news, self._advice.get(country.name), max(cuts, default=0))
            rows.append({"name": country.name, "value": result["score"], "unit": "of 100", "change": None,
                         "latitude": None, "longitude": None, "parts": result["parts"], "articles": news["all"],
                         "advice": self._advice.get(country.name)})
        days = len(self.gdelt.files) / 96
        self.refresh_every = timedelta(minutes=2 if days < 6.9 else 15)
        self.looked_at = f"{days:.1f} days of world news" + (f", without {' or '.join(missing)}" if missing else "")
        return sorted(rows, key=lambda row: -(row["value"] if row["value"] is not None else -1))
