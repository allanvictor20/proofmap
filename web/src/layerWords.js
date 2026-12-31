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
      return `${layer.count === 0 ? 'none found' : (layer.count ?? 0).toLocaleString()}${layer.partial ? ', partly' : ''}`;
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

// Marks that would overlap at this zoom become one. The squares are fixed to the
// ground, so groups stay the same while the map is dragged.
export function cluster(pins, toPixels, size = 52) {
  const cells = new Map();
  for (const pin of pins) {
    const { x, y } = toPixels(pin.item);
    const cell = `${Math.floor(x / size)},${Math.floor(y / size)}`;
    if (!cells.has(cell)) cells.set(cell, []);
    cells.get(cell).push(pin);
  }
  return [...cells.values()].map((group) => ({
    pins: group,
    latitude: group.reduce((sum, pin) => sum + pin.item.latitude, 0) / group.length,
    longitude: group.reduce((sum, pin) => sum + pin.item.longitude, 0) / group.length,
  }));
}

export function countByLayer(pins) {
  const counts = new Map();
  for (const { layer } of pins) counts.set(layer, (counts.get(layer) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1]);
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
