import { describe, expect, it } from 'vitest';
import { ICONS } from './icons.js';
import { byGroup, cluster, countByLayer, layerMessage, matches } from './layerWords.js';

const item = (id, latitude, longitude, more = {}) => ({ id, name: id, latitude, longitude, subtype: '', source: '', details: {}, ...more });

describe('layers', () => {
  it('joins marks that would overlap, and parts them when you zoom in', () => {
    const news = { name: 'news' };
    const power = { name: 'power' };
    const pins = [[news, item('a', 1, 32)], [news, item('b', 1.1, 32)], [power, item('c', 1.2, 32)], [power, item('d', 9, 40)]]
      .map(([layer, one]) => ({ layer, item: one }));
    const zoomedTo = (scale) => (one) => ({ x: one.longitude * scale, y: one.latitude * scale });
    const far = cluster(pins, zoomedTo(20));
    expect(far.map((group) => group.pins.length)).toEqual([3, 1]);
    expect(countByLayer(far[0].pins).map(([layer, count]) => [layer.name, count])).toEqual([['news', 2], ['power', 1]]);
    expect(cluster(pins, zoomedTo(2000))).toHaveLength(4);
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
