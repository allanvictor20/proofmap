"""Fighting, protests, crackdowns and military moves, read from news by GDELT.

Adapted from Osiris (MIT): gdeltEvents.ts. It reads the newest file only, which
covers 15 minutes. This keeps a full week, and merges reports of one event.
"""

import io
import re
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Lock
from urllib.parse import urlparse

from collectors.base import download
from collectors.region import in_east_africa
from core.places import describe_point
from layers.base import UTC, Layer, make_item, saved_json

BASE = "https://data.gdeltproject.org/gdeltv2/"
STEP = timedelta(minutes=15)
KEEP = timedelta(days=7)
AT_ONCE = 48  # files to get in one go, which is 12 hours

# Column numbers in GDELT's event files.
CODE, ROOT, ARTICLES, PLACE_TYPE, PLACE, COUNTRY, LATITUDE, LONGITUDE, ADDED, LINK = (
    26, 28, 33, 51, 52, 53, 56, 57, 59, 60)
WHAT = {"13": "threats", "14": "protests", "15": "military", "17": "crackdown", "18": "conflict",
        "19": "conflict", "20": "conflict"}
CODES = {
    "UG": "Uganda", "KE": "Kenya", "TZ": "Tanzania", "RW": "Rwanda", "BY": "Burundi", "OD": "South Sudan",
    "SU": "Sudan", "ET": "Ethiopia", "ER": "Eritrea", "DJ": "Djibouti", "SO": "Somalia",
    "CG": "Democratic Republic of the Congo", "MI": "Malawi", "ZA": "Zambia", "MZ": "Mozambique", "YM": "Yemen",
}
DEEDS = {
    "14": "Protest", "141": "Demonstration", "142": "Hunger strike", "143": "Strike or boycott",
    "144": "Road or access blocked", "145": "Violent protest or riot", "15": "Show of force", "152": "Police on alert",
    "153": "Troops on alert", "154": "Forces moved", "17": "Pressure or crackdown", "171": "Property seized",
    "172": "Restrictions imposed", "173": "Arrests", "174": "Expulsions", "175": "Violent repression",
    "18": "Assault", "181": "Abduction or hostages", "182": "Physical assault", "183": "Bombing",
    "185": "Attempted killing", "186": "Killing", "19": "Fighting", "190": "Fighting", "191": "Blockade",
    "192": "Territory taken", "193": "Small arms fire", "194": "Shelling", "195": "Air strike",
    "196": "Ceasefire broken", "20": "Mass violence", "202": "Mass killing", "203": "Ethnic cleansing",
}


def read_file(content: bytes) -> dict:
    """Events here, and how many articles were about each country."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        text = archive.read(archive.namelist()[0]).decode("utf-8", "replace")
    rows, totals = [], defaultdict(set)
    for line in text.splitlines():
        cell = line.split("\t")
        if len(cell) < 61 or cell[COUNTRY] not in CODES:
            continue
        totals[cell[COUNTRY]].add(cell[LINK])
        if cell[ROOT] not in WHAT:
            continue
        try:
            latitude, longitude = float(cell[LATITUDE]), float(cell[LONGITUDE])
        except ValueError:
            continue
        rows.append([cell[ADDED], cell[ROOT], cell[CODE], cell[COUNTRY], int(cell[PLACE_TYPE] or 0),
                     cell[PLACE], latitude, longitude, int(cell[ARTICLES] or 1), cell[LINK]])
    return {"rows": rows, "totals": {country: len(links) for country, links in totals.items()}}


class Gdelt:
    """A week of files, shared by several layers. Each file is downloaded once."""

    def __init__(self) -> None:
        self.files: dict[str, dict] | None = None
        self.newest: datetime | None = None
        self._lock = Lock()

    def _newest_file(self) -> datetime:
        text = download(f"{BASE}lastupdate.txt").text
        found = re.search(r"(\d{14})\.export\.CSV\.zip", text)
        if not found:
            raise ValueError("GDELT's list of files is empty")
        return datetime.strptime(found[1], "%Y%m%d%H%M%S").replace(tzinfo=UTC)

    def _get(self, moment: datetime) -> tuple[str, dict | None]:
        stamp = moment.strftime("%Y%m%d%H%M%S")
        try:
            return stamp, read_file(download(f"{BASE}{stamp}.export.CSV.zip").content)
        except Exception as error:
            missing = getattr(getattr(error, "response", None), "status_code", None) == 404
            # The newest file is sometimes announced before it is there, so try that one again later.
            old = datetime.now(UTC) - moment > timedelta(hours=2)
            return stamp, {"rows": [], "totals": {}} if missing and old else None

    def look(self) -> dict[str, dict]:
        with self._lock:
            if self.files is None:
                self.files = saved_json("gdelt", timedelta(days=3650), dict)
            newest = self._newest_file()
            oldest = newest - KEEP
            wanted = [newest - STEP * i for i in range(int(KEEP / STEP))]
            missing = [m for m in wanted if m.strftime("%Y%m%d%H%M%S") not in self.files][:AT_ONCE]
            with ThreadPoolExecutor(6) as pool:
                got = {stamp: file for stamp, file in pool.map(self._get, missing) if file is not None}
            if missing and not got:
                raise ConnectionError("GDELT did not send any of its files")
            first = oldest.strftime("%Y%m%d%H%M%S")
            self.files = {s: f for s, f in {**self.files, **got}.items() if s > first}
            if got:
                saved_json("gdelt", timedelta(0), lambda: self.files)
            self.newest = newest
            return self.files

    @property
    def covered(self) -> str:
        hours = len(self.files or {}) / 4
        return f"{hours:.0f} hours of world news" if hours < 48 else f"{hours / 24:.0f} days of world news"


def merge(files: dict[str, dict], what: set[str], since: datetime) -> list[dict]:
    """One item for each place, kind and day, however many articles repeat it."""
    first = since.strftime("%Y%m%d%H%M%S")
    groups: dict[tuple, dict] = {}
    for stamp, file in files.items():
        if stamp < first:
            continue
        for added, root, code, country, place_type, place, latitude, longitude, articles, link in file["rows"]:
            if WHAT[root] not in what or not in_east_africa(latitude, longitude):
                continue
            key = (WHAT[root], place, added[:8])
            group = groups.setdefault(key, {
                "added": added, "codes": defaultdict(int), "country": country, "vague": place_type == 1,
                "place": place, "latitude": latitude, "longitude": longitude, "links": {}})
            group["added"] = max(group["added"], added)
            group["codes"][code] += 1
            group["links"][link] = max(articles, group["links"].get(link, 0))
    items = []
    for (kind, place, day), g in groups.items():
        code = max(g["codes"], key=lambda c: (g["codes"][c], c))
        deed = DEEDS.get(code[:3]) or DEEDS.get(code[:2]) or kind.capitalize()
        links = sorted(g["links"], key=lambda link: -g["links"][link])
        sites = {urlparse(link).hostname or "" for link in links}
        country = CODES[g["country"]]
        where = country if g["vague"] else describe_point(g["latitude"], g["longitude"])
        items.append(make_item(
            f"gdelt:{kind}:{day}:{place}", f"{deed}, {where}", g["latitude"], g["longitude"], subtype=kind,
            seen_at=datetime.strptime(g["added"], "%Y%m%d%H%M%S").replace(tzinfo=UTC), source="GDELT",
            url=links[0] if links else "",
            details={"Country": country, "Place in the article": place, "Articles": len(links),
                     "Websites": f"{len(sites)}: " + ", ".join(sorted(sites)[:6])},
            note="Only the country is known, so the mark is in its middle." if g["vague"] else
                 "A computer read this in the news and may have misread it. Open the article to check."))
    return sorted(items, key=lambda item: item["seen_at"], reverse=True)


class GdeltLayer(Layer):
    group, source = "Conflict and politics", "GDELT"
    refresh_every = timedelta(minutes=15)

    def __init__(self, gdelt: Gdelt, name: str, title: str, about: str, what: set[str]) -> None:
        self.name, self.title, self.about, self.what = name, title, about, what
        super().__init__()
        self.gdelt = gdelt

    def fetch(self) -> list[dict]:
        files = self.gdelt.look()
        self.looked_at = self.gdelt.covered
        if len(files) < KEEP / STEP:
            # Keep filling in older files, without waiting the full 15 minutes.
            self.refresh_every = timedelta(minutes=1)
        else:
            self.refresh_every = timedelta(minutes=15)
        return merge(files, self.what, self.gdelt.newest - timedelta(days=3))
