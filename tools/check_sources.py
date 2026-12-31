"""Try every live source once: python -m tools.check_sources

Name some layers to try only those: python -m tools.check_sources aircraft satellites
"""

import sys

from collectors.earthquakes import EarthquakeCollector
from collectors.fires import FireCollector
from collectors.health import HealthCollector
from collectors.news import NewsCollector
from collectors.weather import WeatherCollector
from layers.base import SavedLayer
from layers.catalogue import build_layers


def check_events() -> list[str]:
    failed = []
    for collector in (EarthquakeCollector(), FireCollector(), WeatherCollector(), HealthCollector(),
                      NewsCollector()):
        try:
            reports = collector.fetch()
        except Exception as error:
            failed.append(collector.name)
            print(f"FAILED  {collector.name}: {type(error).__name__}: {error}")
            continue
        print(f"works   {collector.name}: {len(reports)} reports, looked at {collector.looked_at}")
    return failed


def check_layers(names: list[str]) -> list[str]:
    failed = []
    for layer in build_layers().values():
        if isinstance(layer, SavedLayer) or (names and layer.name not in names):
            continue
        if layer.needs_key:
            print(f"no key  {layer.name}: optional, get one at {layer.key_url}")
            continue
        layer.refresh_if_due(wait=True)
        if layer.last_error:
            failed.append(layer.name)
            print(f"FAILED  {layer.name}: {layer.last_error}")
            continue
        print(f"{'partly' if layer.partial else 'works':8}{layer.name}: {len(layer.items)} found, looked at {layer.looked_at or 'the whole source'}")
        if layer.partial:
            print(f"          {layer.partial}")
        for item in layer.items[:2]:
            print(f"          - {item['name']}")
    return failed


def main() -> int:
    names = sys.argv[1:]
    print("This takes about two minutes.\n")
    failed = ([] if names else check_events()) + check_layers(names)
    print(f"\nFailed: {', '.join(failed)}" if failed else "\nEvery source that needs no key answered.")
    return len(failed)


if __name__ == "__main__":
    raise SystemExit(main())
