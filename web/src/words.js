// Turns data into the words and marks people see.

const KIND_NAMES = { fire: 'fire', earthquake: 'earthquake', flood: 'flood', landslide: 'landslide', storm: 'storm', volcano: 'volcanic activity' };
const CERTAINTY = { low: 'Possible', medium: 'Likely', high: 'Well-supported' };

export function headline(event) {
  if (event.kind === 'outbreak') {
    if (event.is_over) return `${capital(event.topic)} outbreak reported over`;
    return event.confidence === 'high'
      ? `Confirmed ${event.topic} outbreak`
      : `Unconfirmed reports of ${event.topic}`;
  }
  if (event.kind === 'volcano' && event.topic) return `Heat at ${event.topic} volcano`;
  return `${CERTAINTY[event.confidence]} ${KIND_NAMES[event.kind] ?? event.kind}`;
}

function capital(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function ago(time, now = new Date()) {
  const minutes = Math.max(0, Math.round((now - new Date(time)) / 60000));
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} hour${hours === 1 ? '' : 's'} ago`;
  return `${Math.round(hours / 24)} days ago`;
}

export function where(event) {
  return event.place ?? (onMap(event) ? coordinates(event.latitude, event.longitude) : 'place unknown');
}

// An outbreak covers a whole country, so one dot would claim too much.
export function onMap(event) {
  return event.latitude !== null && event.longitude !== null;
}

export function coordinates(latitude, longitude) {
  const northSouth = latitude >= 0 ? 'north' : 'south';
  const eastWest = longitude >= 0 ? 'east' : 'west';
  return `${Math.abs(latitude).toFixed(2)}° ${northSouth}, ${Math.abs(longitude).toFixed(2)}° ${eastWest}`;
}

export function sourceMessage(source, now = new Date()) {
  const checked = source.last_success ? ago(source.last_success, now) : null;
  switch (source.status) {
    case 'loading':
      return 'loading for the first time';
    case 'fresh':
      return `checked ${checked}`;
    case 'stale':
      return `out of date, last worked ${checked}`;
    default:
      return 'no data, so an empty map does not mean nothing happened';
  }
}

// The surest events first, then the newest, with faded events at the end.
const RANK = { low: 0, medium: 1, high: 2 };
export function bySureness(a, b) {
  return a.is_old - b.is_old
    || RANK[b.confidence] - RANK[a.confidence]
    || new Date(b.last_seen) - new Date(a.last_seen);
}

// "hidden" lists the kinds switched off. "atLeast" is the lowest confidence shown.
export function choose(events, hidden, atLeast) {
  return events.filter((event) => !hidden.includes(event.kind) && RANK[event.confidence] >= RANK[atLeast]);
}

// Heat that only a satellite has seen. There can be thousands of these, so they
// are drawn small, and never drown out better-supported events.
export function isFaint(event) {
  return event.confidence === 'low'
    && event.kind === 'fire'
    && event.independent_reports.every((report) => report.source_type === 'satellite');
}

// The more certain the event, the more solid its mark.
export const FILL = { low: 0.08, medium: 0.5, high: 1 };

// Links come from outside, so only ordinary web addresses are allowed.
export function safeLink(url) {
  return /^https?:\/\//i.test(url ?? '') ? url : null;
}
