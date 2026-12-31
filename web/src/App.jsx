import { useCallback, useEffect, useMemo, useState } from 'react';
import Countries from './Countries.jsx';
import EventMap from './EventMap.jsx';
import EvidenceCard from './EvidenceCard.jsx';
import ItemCard, { Nearby, StackCard } from './ItemCard.jsx';
import Layers from './Layers.jsx';
import Lookup from './Lookup.jsx';
import { useLayers } from './useLayers.js';
import { ago, bySureness, choose, headline, isFaint, onMap, sourceMessage, where } from './words.js';

const LISTED = 50;
const KINDS = [['fire', 'Fires'], ['flood', 'Floods'], ['landslide', 'Landslides'], ['storm', 'Storms'], ['earthquake', 'Earthquakes'],
  ['volcano', 'Volcanoes'], ['outbreak', 'Outbreaks']];
const TABS = [['events', 'Events'], ['layers', 'Layers'], ['countries', 'Countries'], ['lookup', 'Look up']];
const EMPTY = { events: [], sources: [], region: null };

export default function App() {
  const [data, setData] = useState(EMPTY);
  const [updated, setUpdated] = useState(null);
  const [offline, setOffline] = useState(false);
  const [selectedId, setSelectedId] = useState(null);
  const [hidden, setHidden] = useState([]);
  const [atLeast, setAtLeast] = useState('low');
  const [tab, setTab] = useState('events');
  const [chosen, setChosen] = useState(null); // { layer, id }, or { places } for several in one spot
  const { layers, active, toggle: toggleLayer, setActive } = useLayers();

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
  const close = useCallback(() => {
    setSelectedId(null);
    setChosen((now) => now?.from ?? null); // back to the list it was opened from
  }, []);

  const drawnLayers = useMemo(() => layers.filter((layer) => active.includes(layer.name) && layer.items), [layers, active]);
  const chosenLayer = drawnLayers.find((layer) => layer.name === chosen?.layer);
  const chosenItem = chosenLayer?.items.find((item) => item.id === chosen.id);
  const chosenStack = useMemo(() => {
    const wanted = new Set((chosen?.places ?? []).map((place) => `${place.layer} ${place.id}`));
    return drawnLayers.map((layer) => [layer, wanted.size ? layer.items.filter((item) => wanted.has(`${layer.name} ${item.id}`)) : []])
      .filter(([, items]) => items.length > 0);
  }, [chosen, drawnLayers]);
  function selectEvent(id) {
    setChosen(null);
    setSelectedId(id);
  }
  function selectItem(layer, id) {
    if (!active.includes(layer)) toggleLayer(layer); // such as a power station near an event
    setSelectedId(null);
    setChosen((now) => ({ layer, id, from: now?.places ? now : now?.from }));
  }
  function selectStack(places) {
    setSelectedId(null);
    setChosen({ places });
  }

  return (
    <div className="page">
      <EventMap
        events={shown} layers={drawnLayers} region={data.region} selectedId={selectedId} selectedItem={chosen}
        onSelect={selectEvent} onSelectItem={selectItem} onSelectStack={selectStack}
      />
      <main className="panel">
        {offline && (
          <p className="warning" role="alert">
            Can’t reach the proofmap server.{' '}
            {updated ? `Showing data from ${updated.toLocaleTimeString()}.` : 'Check that it is running on port 8000.'}
          </p>
        )}
        {selected ? (
          <EvidenceCard event={selected} onClose={close}>
            {onMap(selected) && <Nearby latitude={selected.latitude} longitude={selected.longitude} onSelect={selectItem} />}
          </EvidenceCard>
        ) : chosenItem ? (
          <ItemCard layer={chosenLayer} item={chosenItem} onSelect={selectItem} onClose={close} />
        ) : chosenStack.length > 0 ? (
          <StackCard groups={chosenStack} onSelect={selectItem} onClose={close} />
        ) : (
          <>
            <h1>proofmap</h1>
            <p>What is happening in East Africa, and where each fact comes from.</p>
            <nav aria-label="Parts of proofmap">
              {TABS.map(([key, label]) => (
                <button key={key} type="button" aria-current={tab === key ? 'page' : undefined} onClick={() => setTab(key)}>{label}</button>
              ))}
            </nav>
            {tab === 'layers' && (
              <Layers layers={layers} active={active} onToggle={toggleLayer} onSelect={selectItem} onClear={() => setActive([])} />
            )}
            {tab === 'countries' && <Countries />}
            {tab === 'lookup' && <Lookup />}
            {tab === 'events' && <>
            <p>Several sources agree on these, or they are marked as unsure. Choose one to see the evidence.</p>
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
                    <button type="button" className={event.kind} onClick={() => selectEvent(event.id)}>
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
            </>}
          </>
        )}
      </main>
    </div>
  );
}
