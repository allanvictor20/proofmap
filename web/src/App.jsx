import { useCallback, useEffect, useMemo, useState } from 'react';
import EventMap from './EventMap.jsx';
import EvidenceCard from './EvidenceCard.jsx';
import { ago, bySureness, choose, headline, isFaint, sourceMessage, where } from './words.js';

const LISTED = 50;
const KINDS = [['fire', 'Fires'], ['flood', 'Floods'], ['landslide', 'Landslides'], ['storm', 'Storms'], ['earthquake', 'Earthquakes'],
  ['volcano', 'Volcanoes'], ['outbreak', 'Outbreaks']];
const EMPTY = { events: [], sources: [], region: null };

export default function App() {
  const [data, setData] = useState(EMPTY);
  const [updated, setUpdated] = useState(null);
  const [offline, setOffline] = useState(false);
  const [selectedId, setSelectedId] = useState(null);
  const [hidden, setHidden] = useState([]);
  const [atLeast, setAtLeast] = useState('low');

  useEffect(() => {
    let timer;
    let active = true;
    async function load() {
      let wait = 60_000;
      try {
        const response = await fetch('/api/events');
        if (!response.ok) throw new Error(`The server answered ${response.status}`);
        const next = await response.json();
        if (!active) return;
        setData(next);
        setUpdated(new Date());
        setOffline(false);
        if (next.sources.some((source) => source.status === 'loading')) wait = 3_000;
      } catch {
        if (!active) return;
        setOffline(true); // keep showing the last good data
        wait = 10_000;
      }
      timer = setTimeout(load, wait);
    }
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, []);

  const shown = useMemo(
    () => choose(data.events, hidden, atLeast).sort(bySureness),
    [data, hidden, atLeast],
  );
  // Heat that only a satellite saw is summed up, or it would bury everything else.
  const listed = shown.filter((event) => !isFaint(event));
  const faint = shown.length - listed.length;
  const toggle = (kind) => setHidden((now) => (now.includes(kind) ? now.filter((k) => k !== kind) : [...now, kind]));
  const selected = data.events.find((event) => event.id === selectedId);
  const close = useCallback(() => setSelectedId(null), []);

  return (
    <div className="page">
      <EventMap events={shown} region={data.region} selectedId={selectedId} onSelect={setSelectedId} />
      <main className="panel">
        {offline && (
          <p className="warning" role="alert">
            Can’t reach the proofmap server.{' '}
            {updated ? `Showing data from ${updated.toLocaleTimeString()}.` : 'Check that it is running on port 8000.'}
          </p>
        )}
        {selected ? (
          <EvidenceCard event={selected} onClose={close} />
        ) : (
          <>
            <h1>proofmap</h1>
            <p>Events in East Africa, and how sure we are. Choose one to see the evidence.</p>
            <ul className="key" aria-label="What the marks mean">
              <li>Confidence:</li>
              {['low', 'medium', 'high'].map((level) => (
                <li key={level}><span className={`mark ${level}`} aria-hidden="true" />{level}</li>
              ))}
            </ul>
            <p className="detail">Tiny rings are heat that only a satellite has seen.</p>
            <section>
              <h2>Sources</h2>
              <ul className="sources">
                {data.sources.map((source) => (
                  <li key={source.name} className={source.status.replace(' ', '-')}>
                    <strong>{source.name}</strong> {sourceMessage(source)}
                  </li>
                ))}
              </ul>
              {data.sources.some((source) => source.looked_at || source.note) && (
                <details>
                  <summary>What each source looked at</summary>
                  <ul className="sources">
                    {data.sources.map((source) => (
                      <li key={source.name} className="detail">
                        <strong>{source.name}</strong> {source.looked_at ?? 'nothing yet'}. {source.note}
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </section>
            <fieldset>
              <legend>Show</legend>
              {KINDS.map(([kind, label]) => (
                <label key={kind} className={kind}>
                  <input type="checkbox" checked={!hidden.includes(kind)} onChange={() => toggle(kind)} />
                  {label}
                </label>
              ))}
              <label className="wide">
                Confidence{' '}
                <select value={atLeast} onChange={(change) => setAtLeast(change.target.value)}>
                  <option value="low">any</option>
                  <option value="medium">medium or high</option>
                  <option value="high">high only</option>
                </select>
              </label>
            </fieldset>
            <section>
              <h2>{listed.length === 0 ? (faint > 0 ? 'Nothing beyond satellite heat' : 'No events to show') : `${listed.length} event${listed.length === 1 ? '' : 's'}`}</h2>
              {faint > 0 && (
                <p className="detail">
                  The map also shows {faint.toLocaleString()} hot spot{faint === 1 ? '' : 's'} that only a satellite has
                  seen. Most are probably farm or grass fires. Choose one on the map for details.
                </p>
              )}
              {listed.length > LISTED && <p className="detail">The {LISTED} surest are listed here.</p>}
              <ul className="events">
                {listed.slice(0, LISTED).map((event) => (
                  <li key={event.id}>
                    <button type="button" className={event.kind} onClick={() => setSelectedId(event.id)}>
                      <span className={`mark ${event.confidence}`} aria-hidden="true" />
                      <span>
                        <strong>{headline(event)}</strong>
                        <span className="detail">{where(event)}, {ago(event.last_seen)}</span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
