// Turns data into the words and marks people see.

const KIND_NAMES = { fire: 'fire', earthquake: 'earthquake', flood: 'flood' };
const CERTAINTY = { low: 'Possible', medium: 'Likely', high: 'Well-supported' };

export function headline(event) {
  return `${CERTAINTY[event.confidence]} ${KIND_NAMES[event.kind] ?? event.kind}`;
}

export function ago(time, now = new Date()) {
  const minutes = Math.max(0, Math.round((now - new Date(time)) / 60000));
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} hour${hours === 1 ? '' : 's'} ago`;
  return `${Math.round(hours / 24)} days ago`;
}

export function place(latitude, longitude) {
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

// The more certain the event, the more solid its mark.
export const FILL = { low: 0.08, medium: 0.5, high: 1 };

// Links come from outside, so only ordinary web addresses are allowed.
export function safeLink(url) {
  return /^https?:\/\//i.test(url ?? '') ? url : null;
}
