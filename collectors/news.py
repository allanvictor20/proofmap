"""Stories about disasters and outbreaks of disease, from news feeds."""

import html
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from defusedxml import ElementTree

from collectors.base import Collector, download
from core.diseases import outbreak_in, without_diseases
from core.models import Report
from core.places import countries_in, countries_in_order, find_place
from core.volcanoes import volcano_named

MAX_AGE = timedelta(days=2)
MAX_OUTBREAK_AGE = timedelta(days=14)  # outbreaks last longer, and so does their ending


@dataclass(frozen=True)
class Feed:
    publisher: str
    url: str
    country: str | None = None  # assumed when a town's name fits two countries


def _all_africa(country: str, code: str) -> Feed:
    # AllAfrica republishes many newspapers, and names each one in the text.
    return Feed("AllAfrica", f"https://allafrica.com/tools/headlines/rdf/{code}/headlines.rdf", country)


FEEDS = [
    Feed("The Independent", "https://www.independent.co.ug/feed/", "Uganda"),
    Feed("Nile Post", "https://nilepost.co.ug/feed", "Uganda"),
    Feed("Capital FM", "https://capitalfm.africa/news/feed/", "Kenya"),
    _all_africa("Uganda", "uganda"),
    _all_africa("Kenya", "kenya"),
    _all_africa("Tanzania", "tanzania"),
    _all_africa("Rwanda", "rwanda"),
    _all_africa("Burundi", "burundi"),
    _all_africa("South Sudan", "southsudan"),
    _all_africa("Ethiopia", "ethiopia"),
    _all_africa("Somalia", "somalia"),
    _all_africa("Democratic Republic of the Congo", "congo_kinshasa"),
]

# Read from top to bottom: "mudslide after floods" is filed as a landslide.
KINDS = {
    "landslide": r"\b(?:land|mud|rock)[- ]?slides?\b",
    "earthquake": r"\b(?:earth)?quakes?\b|\btremors?\b",
    "volcano": r"\bvolcano(?:es)?\b.*\b(?:erupt\w*|lava|ash|smoke|tremors?)|\berupts?\b.*\bvolcano|\blava\b|"
               r"\bvolcanic eruption\b|\bvolcano alert\b",
    "flood": r"\b(?:flash )?flood(?:s|ed|ing|waters?)?\b",
    "storm": r"\b(?:hail|thunder|wind|rain|dust|sand)[- ]?storms?\b|\bcyclones?\b|\bstrong winds?\b|"
             r"\blightning (?:kill|strike|struck|hit|injure)\w*|\bstruck by lightning\b|"
             r"\bstorms? (?:hit|destroy|kill|leave|rip|blow|displace|damage|batter|ravage|sweep)\w*",
    "fire": r"\bfires?\b|\bblazes?\b|\binfernos?\b|\bflames\b|\b(?:wild|bush)fires?\b",
}
# Phrases that use the same words for something else.
NOT_REAL = re.compile(
    r"under fire|cease[- ]?fires?|gun ?fire|cross ?fire|open(?:s|ed)? fire|fires? back|"
    r"line of fire|play(?:s|ing)? with fire|fire shots?|"
    r"\bfires? (?:\w+ ){0,3}(?:ministers?|coach|boss|staff|workers|officials?|chief|director|"
    r"manager|commissioners?|cabinet|aides?)\b|"
    r"\bfires? (?:at|on) (?:the )?(?:protest\w*|crowds?|demonstrators|civilians|suspects?|"
    r"police|soldiers|troops|rebels|students|supporters)|return(?:s|ed)? fire|friendly fire|draws? fire|baptism of fire|on fire form|"
    r"fuel(?:s|led)? the fire|on fire (?:as|with|again|in the)|fire brigades?|fire ?(?:drill|safety|exit|station|truck|engine|extinguisher)s?|"
    r"in flames (?:over|as)|flames? of (?:love|war|hope)|old flames|olympic flame|"
    r"flood(?:s|ed|ing)? (?:the )?(?:market|social|inbox|streets with|with (?!water|rain))|"
    r"flood of (?!water)|\bflood (?:into|to|back)\b|\bquake[- ]hit|flood ?lights?|political (?:earthquake|tremors?|landslide)|"
    r"landslide (?:victory|win|vote)|by a landslide|wins? (?:in )?(?:a )?landslide", re.IGNORECASE)
# Stories that remember, plan or argue, so they are not about something new.
NOT_NEW = re.compile(
    r"\b(?:anniversary|years? (?:after|ago|later|on)|last year|commemorat\w+|remember(?:s|ing)|"
    r"how|tips|insurance|budget|project|funds?|loan|audit|petition|court|compensat\w+|"
    r"drainage plan|control plan|opinion|editorial|explainer)\b|\bin (?:19|20)\d\d\b", re.IGNORECASE)
# Stories about something that has not happened, unless the title reports damage.
NOT_YET = re.compile(
    r"\b(?:preparedness|prevent(?:s|ion|ing)?|warn(?:s|ed|ing)?|risk|could|may|might|forecasts?|"
    r"brace[sd]?|ahead of)\b", re.IGNORECASE)
DAMAGE = re.compile(
    r"\b(?:kill(?:s|ed)?|dead|die[sd]?|death toll|displace[sd]?|destroy(?:s|ed)?|gut(?:s|ted)?|"
    r"raze[sd]?|ravage[sd]?|injure[sd]?|trapped|submerge[sd]?|swe(?:pt|eps?)|burnt|homeless|"
    r"missing|stranded|cut off)\b", re.IGNORECASE)


def kind_of(title: str) -> str | None:
    """What the title says is happening now, or None."""
    text = NOT_REAL.sub(" ", title)
    if NOT_NEW.search(text) or (NOT_YET.search(text) and not DAMAGE.search(text)):
        return None
    return next((kind for kind, pattern in KINDS.items()
                 if re.search(pattern, text, re.IGNORECASE)), None)


def clean(text: str | None) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


@dataclass(frozen=True)
class Story:
    title: str
    summary: str
    link: str
    publisher: str
    country: str | None
    published: datetime


def read_stories(xml: bytes, feed: Feed, now: datetime) -> list[Story]:
    """Every story from the last two weeks in one feed, whatever it is about."""
    root = ElementTree.fromstring(xml)
    if root.tag != "rss":
        raise ValueError("not a news feed")
    items = list(root.iter("item"))
    if not items:
        raise ValueError("the feed has no stories")
    stories = []
    for item in items:
        title, summary = clean(item.findtext("title")), clean(item.findtext("description"))
        link = clean(item.findtext("link"))
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except ValueError:
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        published = min(published.astimezone(timezone.utc), now)
        if not title or not link or now - published > MAX_OUTBREAK_AGE:
            continue

        publisher, country = feed.publisher, feed.country
        credit = re.match(r"\[([^\]]{2,60})\]\s*", summary)
        if credit:  # such as "[Nile Post] Traders in ..."
            publisher, summary = credit.group(1), summary[credit.end():]
        prefix = re.match(r"([A-Z][A-Za-z ]{3,30}):\s+", title)
        if prefix and len(countries_in(prefix.group(1))) == 1:  # such as "Uganda: ..."
            [country] = countries_in(prefix.group(1))
            title = title[prefix.end():]
        stories.append(Story(title, summary[:600], link, publisher, country, published))
    return stories


def outbreak_country(story: Story, over: bool) -> str | None:
    """The one country an outbreak story is about, or None if that is unclear."""
    title = without_diseases(story.title)
    named = countries_in_order(title)
    if len(named) == 1 or (named and over):
        return named[0]  # "Kenya's outbreak over as Congo's goes on" is about Kenya
    if named:
        return None
    town = find_place(title, "", story.country)
    if town:
        return town.country
    named = countries_in_order(without_diseases(story.summary))
    if len(named) > 1:
        return None
    return named[0] if named else story.country


def judge(story: Story, now: datetime) -> tuple[str, Report | None]:
    """What we make of a story: "used", "no place" or "turned down"."""
    common = dict(id=f"news:{story.link}", source=story.publisher, source_type="news",
                  title=story.title, observed_at=story.published, url=story.link,
                  summary=story.summary)

    outbreak = outbreak_in(story.title)
    if outbreak:
        disease, status = outbreak
        country = outbreak_country(story, status == "over")
        if country is None:
            return "no place", None
        return "used", Report(kind="outbreak", latitude=None, longitude=None, topic=disease,
                              country=country, status=status, **common)

    kind = kind_of(story.title)
    if kind is None or now - story.published > MAX_AGE:
        return "turned down", None
    volcano = volcano_named(story.title) if kind == "volcano" else None
    if volcano:
        return "used", Report(kind=kind, latitude=volcano.latitude, longitude=volcano.longitude,
                              topic=volcano.name, **common)
    place = find_place(story.title, story.summary, story.country)
    if place is None:
        return "no place", None
    return "used", Report(kind=kind, latitude=place.latitude, longitude=place.longitude, **common)


def parse(xml: bytes, feed: Feed, now: datetime) -> tuple[list[Report], int, int]:
    """The reports in one feed, how many stories had no clear place, and how many
    stories from the last two days were read in all."""
    stories = read_stories(xml, feed, now)
    judged = [judge(story, now) for story in stories]
    return (
        [report for _, report in judged if report],
        sum(result == "no place" for result, _ in judged),
        sum(now - story.published <= MAX_AGE for story in stories),
    )


class NewsCollector(Collector):
    name = "news"
    source_type = "news"
    refresh_every = timedelta(minutes=15)

    def fetch(self) -> list[Report]:
        now = datetime.now(timezone.utc)

        def read(feed: Feed):
            try:
                return parse(download(feed.url).content, feed, now)
            except Exception as error:
                return error

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(read, FEEDS))
        failures = [f"{feed.publisher} ({feed.country}): {type(result).__name__}"
                    for feed, result in zip(FEEDS, results) if isinstance(result, Exception)]
        if len(failures) == len(FEEDS):
            raise ConnectionError("no news feed could be read: " + "; ".join(failures))

        good = [result for result in results if not isinstance(result, Exception)]
        unplaced = sum(count for _, count, _ in good)
        read_count = sum(count for _, _, count in good)
        if read_count == 0:
            raise ConnectionError("the feeds answered, but no story is from the last 2 days")
        self.looked_at = f"{read_count} stories from the last 2 days, in {len(good)} feeds"
        notes = []
        if failures:
            notes.append(f"{len(failures)} of {len(FEEDS)} feeds failed: {'; '.join(failures)}")
        if unplaced:
            notes.append(f"{unplaced} relevant {'story' if unplaced == 1 else 'stories'} "
                         "left off the map because the place was unclear")
        self.note = ". ".join(notes) or None
        return [report for reports, _, _ in good for report in reports]
