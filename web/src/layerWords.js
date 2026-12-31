// Words and arrangements for layers, kept apart from the page so they can be tested.
import { ago } from './words.js';

export const FIRST_LAYERS = ['aircraft', 'conflict', 'protests', 'internet', 'disasters'];
export const MOVING = ['aircraft', 'ships', 'satellites'];

export function layerMessage(layer, now = new Date()) {
  switch (layer.status) {
    case 'needs key':
      return 'needs a free key';
    case 'loading':
      return 'loading';
    case 'no data':
      return 'the source did not answer';
    case 'stale':
      return `out of date, last worked ${ago(layer.last_success, now)}`;
    default:
      return layer.count === 0 ? 'none found' : (layer.count ?? 0).toLocaleString();
  }
}

export function byGroup(layers) {
  const groups = new Map();
  for (const layer of layers) {
    if (!groups.has(layer.group)) groups.set(layer.group, []);
    groups.get(layer.group).push(layer);
  }
  return [...groups];
}

// Many items can share one spot, such as every headline about a whole country.
// They become one mark with a number, or most of them could never be opened.
export function stack(items) {
  const spots = new Map();
  for (const item of items) {
    if (item.latitude === null || item.longitude === null) continue;
    const spot = `${item.latitude.toFixed(2)},${item.longitude.toFixed(2)}`;
    if (!spots.has(spot)) spots.set(spot, []);
    spots.get(spot).push(item);
  }
  return [...spots.values()];
}

export function matches(item, text) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  const all = [item.name, item.subtype, item.source, ...Object.values(item.details)].join(' ').toLowerCase();
  return words.every((word) => all.includes(word));
}

export function readSaved(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

export function save(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Private windows may refuse. The choice then lasts until the page closes.
  }
}
