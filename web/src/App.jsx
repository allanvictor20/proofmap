import { useCallback, useEffect, useMemo, useState } from 'react';
import EventMap from './EventMap.jsx';
import EvidenceCard from './EvidenceCard.jsx';
import { ago, headline, place, sourceMessage } from './words.js';

const LISTED = 50;
const EMPTY = { events: [], sources: [], region: null };

export default function App() {
  const [data, setData] = useState(EMPTY);
  const [updated, setUpdated] = useState(null);
  const [offline, setOffline] = useState(false);
  const [selectedId, setSelectedId] = useState(null);

  useEffect(() => {
    let timer;
    let active = true;
    async function load() {
      let wait = 60_000;
      try {
        const response = await fetch('/events');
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

  const newest = useMemo(
    () => [...data.events].sort((a, b) => new Date(b.last_seen) - new Date(a.last_seen)),
    [data],
  );
  const selected = data.events.find((event) => event.id === selectedId);
  const close = useCallback(() => setSelectedId(null), []);

  return (
    <div className="page">
      <EventMap events={data.events} region={data.region} selectedId={selectedId} onSelect={setSelectedId} />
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
            <section>
              <h2>Sources</h2>
              <ul className="sources">
                {data.sources.map((source) => (
                  <li key={source.name} className={source.status.replace(' ', '-')}>
                    <strong>{source.name}</strong> {sourceMessage(source)}
                  </li>
                ))}
              </ul>
            </section>
            <section>
              <h2>{newest.length === 0 ? 'No events to show' : `Newest of ${newest.length} events`}</h2>
              <ul className="events">
                {newest.slice(0, LISTED).map((event) => (
                  <li key={event.id}>
                    <button type="button" className={event.kind} onClick={() => setSelectedId(event.id)}>
                      <span className={`mark ${event.confidence}`} aria-hidden="true" />
                      <span>
                        <strong>{headline(event)}</strong>
                        <span className="detail">{ago(event.last_seen)}, {place(event.latitude, event.longitude)}</span>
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
