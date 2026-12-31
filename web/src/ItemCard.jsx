import { useEffect, useRef, useState } from 'react';
import { colourOf } from './icons.js';
import { ItemButton } from './Layers.jsx';
import { ago, coordinates, safeLink } from './words.js';

export function Nearby({ latitude, longitude, exceptId, onSelect }) {
  const [places, setPlaces] = useState([]);
  useEffect(() => {
    let active = true;
    fetch(`/api/near?latitude=${latitude}&longitude=${longitude}`)
      .then((response) => (response.ok ? response.json() : []))
      .then((found) => active && setPlaces(found.filter((place) => place.id !== exceptId)))
      .catch(() => {}); // a helpful extra, so its absence is not worth a warning
    return () => { active = false; };
  }, [latitude.toFixed(1), longitude.toFixed(1), exceptId]);
  if (places.length === 0) return null;
  return (
    <section>
      <h3>Within 50 km</h3>
      <ul>
        {places.map((place) => (
          <li key={place.id}>
            <button type="button" className="link" onClick={() => onSelect(place.layer, place.id)}>{place.name}</button>
            <span className="detail">{place.layer_title}, {place.km} km away</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

const LISTED = 30;

export function StackCard({ groups, onSelect, onClose }) {
  const title = useRef(null);
  useEffect(() => title.current.focus(), []);
  const total = groups.reduce((sum, [, items]) => sum + items.length, 0);
  return (
    <article className="card">
      <button type="button" className="back" onClick={onClose}>Back</button>
      <h2 ref={title} tabIndex={-1}>{total} in one place</h2>
      {groups.map(([layer, items]) => (
        <section key={layer.name}>
          <h3>{layer.title}</h3>
          <ul className="events">{items.slice(0, LISTED).map((item) => <ItemButton key={item.id} layer={layer} item={item} onSelect={onSelect} />)}</ul>
          {items.length > LISTED && <p className="detail">And {items.length - LISTED} more. Search for them in the Layers tab.</p>}
        </section>
      ))}
    </article>
  );
}

export default function ItemCard({ layer, item, onSelect, onClose }) {
  const title = useRef(null);
  useEffect(() => title.current.focus(), [item.id]);
  const link = safeLink(item.url);
  const stream = safeLink(item.stream);
  return (
    <article className="card" style={{ '--mark': colourOf(layer, item) }}>
      <button type="button" className="back" onClick={onClose}>Back</button>
      <h2 ref={title} tabIndex={-1} className={item.name.length > 50 ? 'long' : undefined}>{item.name}</h2>
      <p className="detail">
        {layer.title}, {coordinates(item.latitude, item.longitude)}
        {item.seen_at && <><br />Seen {ago(item.seen_at)}</>}
      </p>
      {item.note && <p className="advice">{item.note}</p>}
      {stream && <audio controls src={stream} key={stream}>Your browser cannot play this station.</audio>}
      <dl>
        {Object.entries(item.details).map(([name, value]) => (
          <div key={name}><dt>{name}</dt><dd>{value}</dd></div>
        ))}
        <div><dt>Source</dt><dd>{item.source}</dd></div>
      </dl>
      {link && <p><a href={link} target="_blank" rel="noreferrer">Open the source page</a></p>}
      <Nearby latitude={item.latitude} longitude={item.longitude} exceptId={item.id} onSelect={onSelect} />
    </article>
  );
}
