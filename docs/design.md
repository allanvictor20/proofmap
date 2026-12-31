# Design notes

## The rule everything follows

Never show a claim without its evidence, its age and its weaknesses.

## How a report becomes an event

1. **Collect.** Each collector turns one source into reports.
2. **Store.** Reports are kept for a week in a small database.
3. **Group.** Reports of the same kind, close in place and time, become an event.
4. **Judge.** Copies are removed, then independent sources are counted.
5. **Explain.** The card lists reasons, other explanations and gaps.

## How confidence is decided

| Confidence | When |
|---|---|
| Low | One independent source |
| Medium | Two independent sources, or an official automatic measurement |
| High | Three independent sources of at least two types, or an official measurement checked by a specialist |

Outbreaks are stricter. They stay at low, however many papers report them, until
the World Health Organization confirms them.

## Decisions

1. **Only a source can correct its own report.** Events are worked out from
   reports, so the rules can change without losing evidence.
2. **Copies are not evidence.** Stories count once if they share a publisher, a
   news agency, 60% of their title words, or 30% of their phrases.
3. **Luck is not evidence.** Heat is common in the burning season. If many hot
   spots surround a town, a satellite match with a story there is set aside.
4. **No guessing about places.** If a town's name fits two countries, or looks
   like an ordinary word, the story is left off the map and counted on the page.
5. **Silence is not safety.** Each source is "fresh", "stale" or "no data", and
   says how much it looked at. A file that is empty for the whole world counts
   as a failure. We learnt this when a retired satellite's empty file looked like
   "no fires".
6. **Uncertain events look uncertain.** Marks go from hollow to solid.
7. **A clue is not an event.** Heavy rain can support a landslide that somebody
   reported, but rain alone never puts a landslide on the map.
8. **Outbreaks get extra care.** A false alarm does real harm. So news alone never
   confirms one, an outbreak is never drawn as a dot, and "declared over" is
   believed until there are newer reports.
9. **A volcano is not a fire.** Heat near a volcano that often erupts is labelled
   as the volcano's.
10. **Events, not people.** proofmap does not track individuals.

## Considered and left out

- **The Global Disaster Alert and Coordination System.** Its flood positions can
  cover a whole region, and its alerts build on sources we already use, so
  counting it could count the same evidence twice. It is shown as a layer instead.

## Layers

Events are weighed for how sure we are. Layers are not, so each item shows its source and age.

- A layer downloads only while a page shows it. After a failure it waits twice as long each time.
- Aircraft and ships that are too old are removed, because an old position looks like a current one.
- Shared downloads are made once: aircraft and jamming use one sweep, and conflict layers use one set of files.
- Marks that would overlap become one numbered mark, whose strip shows the kinds inside. Choosing it zooms in,
  and opens a list once everything is in one spot. Aircraft, ships and satellites are never joined.
- When only part of a layer arrives, it says which part is missing and keeps the last good data.
- Wildfire notices from disaster services are left out, because they come from the same satellites as our fires.
- Osiris’s cable map contains hundreds of invented lines, so ours is from ShadowBroker, which has only real cables.

Left out of the three projects, and why:

- Looking up a person by username, phone number or leaked passwords, and scanning other people’s computers: these
  can harm people, and scanning without permission can be a crime. Known private owners of aircraft are not named either.
- Osiris’s hidden identity for downloads. proofmap says who it is.
- Layers with nothing in East Africa, such as the front line in Ukraine, nuclear sites and rain radar.
- Lake levels from satellites, live traffic, and World Monitor’s stock exchange and company pages, for now.

## Known limits


- The limits (5, 10 and 25 km, 24 hours, 50 mm, 75 km/h, 60%, 30%, 15%) are guesses that
  need real examples.
- News is read by word rules, in English only. Swahili, Luganda, French, Amharic
  and Somali stories are missed.
- News is placed at the centre of a town. Neighbourhoods and rivers are unknown.
- Stories that name only a country or region are left off the map.
- Rain and wind come from a weather model, not from measurements. It can miss
  small, sudden storms.
- Two satellites are used. They pass only a few times a day and cannot see
  through thick cloud.
- The World Health Organization lists only serious or unusual outbreaks, and rarely
  says when one ends. Smaller confirmed outbreaks stay at low.
- If no feed carries the news that an outbreak has ended, it stays on the page for
  up to 45 days after its last report.
- Only four volcanoes are known, and their reach is a guess.
- Other explanations come from a fixed list for each kind of event.

## Before a public launch

- Use a proper map provider. OpenStreetMap's shared server is for light use.
- Check the terms of each news feed. Open-Meteo is free only for non-commercial
  use.
- Check the data that is not free for business use, listed in the credits.
