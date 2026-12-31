"""Try every live source once: python -m tools.check_sources"""

from collectors.earthquakes import EarthquakeCollector
from collectors.fires import FireCollector
from collectors.health import HealthCollector
from collectors.news import NewsCollector
from collectors.weather import WeatherCollector


def main() -> int:
    failed = 0
    for collector in (EarthquakeCollector(), FireCollector(), WeatherCollector(), HealthCollector(),
                      NewsCollector()):
        print(f"\n{collector.name}")
        try:
            reports = collector.fetch()
        except Exception as error:
            failed += 1
            print(f"  FAILED  {type(error).__name__}: {error}")
            continue
        print(f"  answered, {len(reports)} reports for East Africa")
        print(f"  looked at {collector.looked_at}")
        if collector.note:
            print(f"  note: {collector.note}")
        for report in reports[:5]:
            print(f"  - [{report.kind}] {report.title} ({report.source})")
    print("\nAll sources answered with real data." if not failed else f"\n{failed} source(s) failed.")
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
