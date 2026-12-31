import { describe, expect, it } from 'vitest';
import { ago, headline, place, safeLink, sourceMessage } from './words.js';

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
    expect(place(0.35, 32.58)).toBe('0.35° north, 32.58° east');
    expect(place(-0.61, 30.65)).toBe('0.61° south, 30.65° east');
  });

  it('never presents missing data as calm', () => {
    expect(sourceMessage({ status: 'no data' }, now)).toContain('does not mean nothing happened');
  });

  it('refuses links that are not web addresses', () => {
    expect(safeLink('https://example.org')).toBe('https://example.org');
    expect(safeLink('javascript:alert(1)')).toBeNull();
  });
});
