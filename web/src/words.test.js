import { describe, expect, it } from 'vitest';
import { ago, bySureness, choose, headline, isFaint, onMap, safeLink, sourceMessage, where } from './words.js';

const now = new Date('2027-01-01T12:00:00Z');

describe('words', () => {
  it('sounds less sure when the evidence is weak', () => {
    expect(headline({ kind: 'fire', confidence: 'low' })).toBe('Possible fire');
    expect(headline({ kind: 'fire', confidence: 'medium' })).toBe('Likely fire');
  });

  it('describes age in plain words', () => {
    expect(ago('2027-01-01T11:59:00Z', now)).toBe('1 minute ago');
    expect(ago('2027-01-01T09:00:00Z', now)).toBe('3 hours ago');
    expect(ago('2026-12-29T12:00:00Z', now)).toBe('3 days ago');
  });

  it('names both sides of the equator', () => {
    const at = (latitude, longitude) => where({ place: null, latitude, longitude });
    expect(at(0.35, 32.58)).toBe('0.35° north, 32.58° east');
    expect(at(-0.61, 30.65)).toBe('0.61° south, 30.65° east');
    expect(where({ place: 'Gulu, Uganda' })).toBe('Gulu, Uganda');
  });

  it('never presents missing data as calm', () => {
    expect(sourceMessage({ status: 'no data' }, now)).toContain('does not mean nothing happened');
  });

  it('puts the surest events first and can filter them', () => {
    const event = (id, kind, confidence, is_old = false) => ({ id, kind, confidence, is_old, last_seen: now });
    const events = [
      event('a', 'fire', 'low'), event('b', 'fire', 'high', true),
      event('c', 'flood', 'medium'), event('d', 'earthquake', 'high'),
    ];
    const ids = (list) => list.map((item) => item.id).join('');
    expect(ids([...events].sort(bySureness))).toBe('dcab');
    expect(ids(choose(events, ['fire'], 'low'))).toBe('cd');
    expect(ids(choose(events, [], 'medium'))).toBe('bcd');
  });

  it('quietens heat that only a satellite saw', () => {
    const event = (...types) => ({ kind: 'fire', confidence: 'low', independent_reports: types.map((source_type) => ({ source_type })) });
    expect(isFaint(event('satellite'))).toBe(true);
    expect(isFaint(event('news'))).toBe(false);
    expect(isFaint({ ...event('satellite'), kind: 'volcano' })).toBe(false);
  });

  it('is careful with outbreaks', () => {
    const event = { kind: 'outbreak', topic: 'cholera', confidence: 'low', is_over: false, latitude: null, longitude: null };
    expect(headline(event)).toBe('Unconfirmed reports of cholera');
    expect(headline({ ...event, confidence: 'high' })).toBe('Confirmed cholera outbreak');
    expect(headline({ ...event, confidence: 'high', is_over: true })).toBe('Cholera outbreak reported over');
    expect(onMap(event)).toBe(false);
  });

  it('refuses links that are not web addresses', () => {
    expect(safeLink('https://example.org')).toBe('https://example.org');
    expect(safeLink('javascript:alert(1)')).toBeNull();
  });
});
