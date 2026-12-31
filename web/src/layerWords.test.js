import { describe, expect, it } from 'vitest';
import { ICONS } from './icons.js';
import { byGroup, layerMessage, matches, stack } from './layerWords.js';

const item = (id, latitude, longitude, more = {}) => ({ id, name: id, latitude, longitude, subtype: '', source: '', details: {}, ...more });

describe('layers', () => {
  it('puts items on one spot into one mark, and leaves out those with no place', () => {
    const spots = stack([item('a', 1, 32), item('b', 1.001, 32), item('c', 2, 32), item('d', null, null)]);
    expect(spots.map((spot) => spot.length)).toEqual([2, 1]);
  });

  it('does not mistake silence for nothing', () => {
    expect(layerMessage({ status: 'fresh', count: 0 })).toBe('none found');
    expect(layerMessage({ status: 'no data' })).toBe('the source did not answer');
    expect(layerMessage({ status: 'needs key' })).toBe('needs a free key');
  });

  it('searches the details as well as the name', () => {
    const plane = item('KQA508', 0, 36, { details: { 'Registered in': 'Kenya' }, subtype: 'airline' });
    expect(matches(plane, 'kenya airline')).toBe(true);
    expect(matches(plane, 'uganda')).toBe(false);
  });

  it('keeps the order of groups and has shapes that can be drawn', () => {
    expect(byGroup([{ group: 'A' }, { group: 'B' }, { group: 'A' }]).map(([name, layers]) => [name, layers.length]))
      .toEqual([['A', 2], ['B', 1]]);
    for (const path of Object.values(ICONS)) expect(path).toMatch(/^M[\d\s.,a-zA-Z-]+$/);
  });
});
