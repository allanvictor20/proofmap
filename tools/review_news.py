"""Show how the news reader judged real headlines: python -m tools.review_news

It lists every recent headline with a related word, and says what happened to it.
Look for real events that were turned down, and for false alarms on the map.
"""

import re
import sys
from datetime import datetime, timezone

from collectors.base import download
from collectors.news import FEEDS, kind_of, read_stories
from core.places import find_place

RELATED = re.compile(
    r"\b(?:\w*fires?|fired|ablaze|blazes?|infernos?|flam\w+|burn\w*|\w*flood\w*|\w*slides?|"
    r"\w*quakes?|tremors?|\w*storms?|stormed|winds?|lightning|cyclones?|hail\w*|rains?|rainfall|"
    r"downpours?|drown\w*|submerge\w*|washed away|collaps\w+)\b", re.IGNORECASE)


def verdict(story) -> str:
    kind = kind_of(story.title)
    if kind is None:
        return "TURNED DOWN"
    place = find_place(story.title, story.summary, story.country)
    return f"ON THE MAP   {kind}, {place.name}" if place else f"NO PLACE     {kind}"


def main() -> None:
    # Some Windows consoles cannot print every character in a headline.
    sys.stdout.reconfigure(errors="replace")
    now, seen, read = datetime.now(timezone.utc), set(), 0
    for feed in FEEDS:
        try:
            stories = read_stories(download(feed.url).content, feed, now)
        except Exception as error:
            print(f"FAILED       {feed.publisher} ({feed.country}): {type(error).__name__}")
            continue
        read += len(stories)
        for story in stories:
            if story.title.lower() in seen or not RELATED.search(story.title):
                continue
            seen.add(story.title.lower())
            print(f"{verdict(story)}\n    {story.title} ({story.publisher})")
    print(f"\nRead {read} stories. {len(seen)} different headlines had a related word.")


if __name__ == "__main__":
    main()
