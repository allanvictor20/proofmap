# Design notes

## The rule everything follows

Never show a claim without its evidence, its age and its weaknesses.

## Decisions so far

1. **Reports are never edited.** Events are worked out from them, so the
   grouping rules can change without losing evidence.
2. **Copies are not evidence.** Two news titles that share at least 60% of
   their words count as one source.
3. **Silence is not safety.** Every source is "fresh", "stale" or "no data".
4. **Events, not people.** proofmap does not track individuals.

## Known limits

- Copy detection compares titles only. It misses reworded copies.
- The limits of 25 km, 24 hours and 60% are guesses that need real examples.
- Satellite heat is not always fire. Volcanoes and factories also appear.
- Farm fires less than 25 km apart are joined into one event.
- Reports live in memory and are lost when the server stops.
- The evidence card's "other explanation" and "missing" parts are not built.

## Next steps

1. A news collector.
2. A database for reports.
3. The map and the evidence card.
