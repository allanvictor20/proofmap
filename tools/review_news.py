"""Show how the news reader judged real headlines: python -m tools.review_news

It lists every headline from the last two weeks with a related word, and says what happened to it.
Look for real events that were turned down, and for false alarms that were used.
"""

import re
import sys
from datetime import datetime, timezone

from collectors.base import download
from collectors.news import FEEDS, judge, read_stories
from core.diseases import disease_in
from core.places import describe_point

RELATED = re.compile(
    r"\b(?:\w*fires?|fired|ablaze|blazes?|infernos?|flam\w+|burn\w*|\w*flood\w*|\w*slides?|"
    r"\w*quakes?|tremors?|\w*storms?|stormed|winds?|lightning|cyclones?|hail\w*|rains?|rainfall|"
    r"downpours?|volcan\w*|lava|outbreaks?|epidemic|drown\w*|submerge\w*|washed away|collaps\w+)\b", re.IGNORECASE)


def verdict(story, now) -> str:
    result, report = judge(story, now)
    if report is None:
        return "NO PLACE" if result == "no place" else "TURNED DOWN"
    if report.kind == "outbreak":
        ending = ", over" if report.status == "over" else ""
        return f"USED         outbreak of {report.topic}, {report.country}{ending}"
    return f"USED         {report.kind}, {describe_point(report.latitude, report.longitude)}"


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
            if story.title.lower() in seen or not (
                RELATED.search(story.title) or disease_in(story.title)
            ):
                continue
            seen.add(story.title.lower())
            print(f"{verdict(story, now)}\n    {story.title} ({story.publisher})")
    print(f"\nRead {read} stories. {len(seen)} different headlines had a related word.")


if __name__ == "__main__":
    main()
