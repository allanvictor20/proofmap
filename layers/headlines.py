"""Headlines about anything at all, placed on the map, plus chosen Telegram channels.

The feed list is from World Monitor (AGPL-3.0). Reading the public web page of a
Telegram channel is how ShadowBroker and Osiris do it too.
"""

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from urllib.parse import urlparse
from xml.etree.ElementTree import tostring

from defusedxml import ElementTree

from collectors.base import download
from collectors.news import FEEDS, Feed, Story, clean, read_stories
from collectors.region import EAST, NORTH, SOUTH, WEST
from core.places import countries_in_order, find_place
from layers.base import UTC, Layer, make_item
from layers.countries import COUNTRIES

MAX_AGE = timedelta(days=2)
COUNTRY_SPOTS = {country.name: country for country in COUNTRIES}


MORE_FEEDS = [
    Feed("Eye Radio", "https://www.eyeradio.org/feed/", "South Sudan"),
    Feed("Addis Fortune", "https://addisfortune.news/feed", "Ethiopia"),
    Feed("Daily News", "https://dailynews.co.tz/feed/", "Tanzania"),
]
# These papers have no feed that we can read, so World Monitor finds them through Google News.
# It asks once for each paper. We ask for four at a time, because Google turns away many requests.
THROUGH_GOOGLE = {
    "monitor.co.ug": Feed("Daily Monitor", "", "Uganda"), "nation.africa": Feed("Nation", "", "Kenya"),
    "citizen.digital": Feed("Citizen Digital", "", "Kenya"), "thecitizen.co.tz": Feed("The Citizen", "", "Tanzania"),
    "radiotamazuj.org": Feed("Radio Tamazuj", "", "South Sudan"), "addisstandard.com": Feed("Addis Standard", "", "Ethiopia"),
    "sudantribune.net": Feed("Sudan Tribune", "", "Sudan"), "garoweonline.com": Feed("Garowe Online", "", "Somalia"),
    "hiiraan.com": Feed("Hiiraan Online", "", "Somalia"),
}


def google_address(sites: list[str]) -> str:
    wanted = "+OR+".join(f"site:{site}" for site in sites)
    return f"https://news.google.com/rss/search?q=({wanted})+when:2d&hl=en-US&gl=US&ceid=US:en"


def read_google(xml: bytes, sites: list[str], now: datetime) -> dict[str, list[Story]]:
    """Sort the answer by newspaper, using the address that comes with each story."""
    piles: dict[str, list] = {}
    for item in ElementTree.fromstring(xml).iter("item"):
        source = item.find("source")
        host = urlparse(source.get("url", "")).hostname or "" if source is not None else ""
        site = next((site for site in sites if host == site or host.endswith(f".{site}")), None)
        if site:
            piles.setdefault(site, []).append(tostring(item))
    return {site: read_stories(b"<rss>" + b"".join(items) + b"</rss>", THROUGH_GOOGLE[site], now)
            for site, items in piles.items()}


TOPICS = [
    ("security", r"\b(?:kill|attack|shoot|shot|gun|bomb|blast|explo|army|troops|soldier|military|rebel|militia|police|"
                 r"terror|al[- ]shabaab|m23|adf\b|rsf\b|updf|clash|fight|war\b|murder|arrest|kidnap|abduct|raid|robber)"),
    ("politics", r"\b(?:president|minister|parliament|\bmps?\b|election|vote|opposition|party|senate|cabinet|govern|"
                 r"protest|court|constitution|treaty|diplomat|ambassador|summit)"),
    ("disaster", r"\b(?:flood|fire|landslide|mudslide|earthquake|drought|storm|cyclone|accident|crash|collapse|drown)"),
    ("health", r"\b(?:health|hospital|disease|outbreak|cholera|ebola|malaria|mpox|vaccin|doctor|nurse|hiv)"),
    ("economy", r"\b(?:econom|bank|shilling|tax|trade|export|import|price|fuel|oil|market|invest|loan|debt|budget|coffee|"
                r"business|company|telecom)"),
]


def topic_of(title: str) -> str:
    return next((topic for topic, words in TOPICS if re.search(words, title, re.IGNORECASE)), "other")


def place_story(story: Story) -> tuple[float, float, str, bool] | None:
    """Where a story is about, and whether that is a town or just a country."""
    town = find_place(story.title, story.summary, story.country)
    if town:
        return town.latitude, town.longitude, f"{town.name}, {town.country}", True
    named = [c for c in countries_in_order(story.title) if c in COUNTRY_SPOTS] or [story.country]
    spot = COUNTRY_SPOTS.get(named[0])
    return (spot.latitude, spot.longitude, spot.name, False) if spot else None


def to_items(stories: list[Story], now: datetime) -> list[dict]:
    items, seen = [], set()
    for story in sorted(stories, key=lambda s: s.published, reverse=True):
        title = re.sub(rf"\s+[-–|]\s+{re.escape(story.publisher)}$", "", story.title, flags=re.IGNORECASE)
        title = re.sub(r"\s+-\s+[\w.]+\.(?:com|org|net|co\.\w+|africa|digital)$", "", title)
        fingerprint = re.sub(r"\W+", "", title.lower())
        place = place_story(story)
        if now - story.published > MAX_AGE or fingerprint in seen or place is None:
            continue
        seen.add(fingerprint)
        latitude, longitude, where, exact = place
        topic = topic_of(title)
        items.append(make_item(
            f"headline:{story.link}", title, latitude, longitude, subtype=topic, url=story.link, source=story.publisher,
            seen_at=story.published, details={"Newspaper": story.publisher, "Topic": topic, "Place": where},
            note="" if exact else "No town was named, so the mark is in the middle of the country."))
    return items


class HeadlineLayer(Layer):
    name, title, group = "headlines", "News headlines", "Conflict and politics"
    source = "East African newspapers and stations"
    about = "Everything the papers wrote in the last two days, on any topic. Nothing here has been checked."
    refresh_every = timedelta(minutes=15)

    pause = 3  # seconds between questions to Google

    def __init__(self) -> None:
        super().__init__()
        self.stories: dict[str, list[Story]] = {}  # the last good answer from each feed

    def fetch(self) -> list[dict]:
        now = datetime.now(UTC)
        feeds, silent, answered = FEEDS + MORE_FEEDS, [], 0

        def read(feed: Feed) -> list[Story] | None:
            try:
                return read_stories(download(feed.url).content, feed, now)
            except Exception:
                return None

        with ThreadPoolExecutor(6) as pool:
            for feed, stories in zip(feeds, pool.map(read, feeds)):
                if stories is None:
                    silent.append(feed.publisher)
                else:
                    self.stories[feed.url] = stories
                    answered += 1
        sites = list(THROUGH_GOOGLE)
        for start in range(0, len(sites), 4):
            group = sites[start:start + 4]
            time.sleep(self.pause)
            try:
                found = read_google(download(google_address(group)).content, group, now)
            except Exception:
                found = {}
            self.stories.update(found)
            answered += len(found)
            silent += [THROUGH_GOOGLE[site].publisher for site in group if site not in found]
        if not answered:
            raise ConnectionError("no news feed answered")
        self.looked_at = f"{answered} of {len(feeds) + len(sites)} feeds"
        self.partial = f"nothing new from {', '.join(sorted(set(silent)))}" if silent else ""
        # A feed that is silent now keeps its older stories, until they are two days old.
        return to_items([story for stories in self.stories.values() for story in stories], now)


def read_channel(page: str, channel: str, now: datetime) -> list[dict]:
    """The posts on a public channel's web page that name a place we know."""
    items = []
    for block in page.split('data-post="')[1:]:
        number = block[:block.index('"')]
        text = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', block, re.DOTALL)
        moment = re.search(r'<time[^>]*datetime="([^"]+)"', block)
        if not text or not moment or not re.fullmatch(r"[\w/]+", number):
            continue
        words = clean(text[1].replace("<br", " <br"))
        when = min(datetime.fromisoformat(moment[1]).astimezone(UTC), now)
        story = Story(words[:200], words[:600], f"https://t.me/{number}", channel, None, when)
        named = countries_in_order(words)
        place = place_story(Story(story.title, story.summary, story.link, channel, named[0] if named else None, when))
        if place is None:
            continue
        latitude, longitude, where, exact = place
        items.append(make_item(
            f"telegram:{number}", words[:120] + ("…" if len(words) > 120 else ""), latitude, longitude, subtype="telegram",
            url=story.link, source=f"@{channel}", seen_at=when, details={"Channel": f"@{channel}", "Place": where},
            note="Anyone can post anything on Telegram. Treat this as a rumour until something else agrees."))
    return items


class TelegramLayer(Layer):
    name, title, group = "telegram", "Telegram channels", "Conflict and politics"
    source = "Public Telegram channels you choose"
    about = "Posts that name a place in East Africa. List the channels in the .env file, with commas between them."
    refresh_every = timedelta(minutes=10)
    key, key_url = "TELEGRAM_CHANNELS", "https://t.me"

    def fetch(self) -> list[dict]:
        now = datetime.now(UTC)
        channels = [c.strip().lstrip("@") for c in os.environ[self.key].split(",")]
        channels = [c for c in channels if re.fullmatch(r"\w{4,40}", c)][:20]
        items, answered = [], 0
        for channel in channels:
            try:
                items += read_channel(download(f"https://t.me/s/{channel}").text, channel, now)
                answered += 1
            except Exception as error:
                failure = error
        if channels and not answered:
            raise failure
        self.looked_at = f"{answered} of {len(channels)} channels"
        return items


class DeathsLayer(Layer):
    """World Monitor (AGPL-3.0) reads the same source in seed-ucdp-events.mjs."""

    name, title, group = "battles", "Deadly violence, checked by researchers", "Conflict and politics"
    source = "Uppsala Conflict Data Program"
    about = "Events where people died, checked by university researchers. It is careful, so it runs months behind."
    refresh_every = timedelta(days=1)
    key, key_url = "UCDP_ACCESS_TOKEN", "https://ucdp.uu.se/apidocs/"
    KINDS = {1: "involving a government", 2: "between armed groups", 3: "against civilians"}

    def fetch(self) -> list[dict]:
        today = datetime.now(UTC).date()
        years = [today.year % 100, today.year % 100 - 1]
        versions = [f"{year}.0.{month}" for year in years for month in range(12, 0, -1)] + [f"{y}.1" for y in years]
        for version in versions:
            try:
                answer = download(f"https://ucdpapi.pcr.uu.se/api/gedevents/{version}", timeout=60, params={
                    "pagesize": 1000, "page": 0, "StartDate": str(today - timedelta(days=365)),
                    "Geography": f"{SOUTH} {WEST},{NORTH} {EAST}"},
                    extra_headers={"x-ucdp-access-token": os.environ[self.key]}).json()
            except Exception as error:
                failure = error
                if getattr(getattr(error, "response", None), "status_code", None) in (401, 403):
                    raise PermissionError("the UCDP token was refused") from error
                continue
            if answer.get("Result"):
                break
        else:
            raise failure
        self.looked_at = f"version {version}"
        return [make_item(
            f"ucdp:{row['id']}", f"{row['best']} killed, {row['where_coordinates']}", float(row["latitude"]),
            float(row["longitude"]), subtype="conflict", source=self.source,
            seen_at=datetime.fromisoformat(row["date_start"][:10]).replace(tzinfo=UTC),
            url="https://ucdp.uu.se/", details={
                "Deaths": f"{row['best']} (between {row['low']} and {row['high']})", "Between": row["dyad_name"],
                "Violence": self.KINDS.get(row["type_of_violence"]), "Country": row["country"]})
            for row in answer["Result"]]
