# Design notes

## The rule everything follows

Never show a claim without its evidence, its age and its weaknesses.

## Decisions so far

1. **Reports are never edited.** Events are worked out from them, so the
   grouping rules can change without losing evidence.
2. **Copies are not evidence.** Two news titles that share at least 60% of
   their words count as one source.
3. **Silence is not safety.** Every source is "fresh", "stale" or "no data".
4. **Uncertain events look uncertain.** Marks go from hollow to solid as
   confidence rises.
5. **Events, not people.** proofmap does not track individuals.

## Known limits

- Copy detection compares titles only. It misses reworded copies.
- The limits of 25 km, 24 hours and 60% are guesses that need real examples.
- Satellite heat is not always fire. Volcanoes and factories also appear.
- Farm fires less than 25 km apart are joined into one event.
- Reports live in memory and are lost when the server stops.
- Other explanations come from a fixed list for each kind of event.
- Without a news collector, even a confirmed earthquake stays at low confidence.
- The map pictures come from OpenStreetMap's shared server, which is meant for
  light use. A public launch needs a proper map provider.

## Next steps

1. A news collector.
2. A database for reports.
