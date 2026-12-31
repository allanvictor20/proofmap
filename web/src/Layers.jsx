import { useState } from 'react';
import { colourOf, iconMarkup } from './icons.js';
import { byGroup, layerMessage, matches } from './layerWords.js';
import { ago } from './words.js';

const LISTED = 40;

function Icon({ layer, item }) {
  return <span className="icon" style={{ '--mark': colourOf(layer, item) }} dangerouslySetInnerHTML={{ __html: iconMarkup(layer.name) }} />;
}

export function ItemButton({ layer, item, onSelect }) {
  return (
    <li>
      <button type="button" onClick={() => onSelect(layer.name, item.id)}>
        <Icon layer={layer} item={item} />
        <span>
          <strong>{item.name}</strong>
          <span className="detail">{[item.subtype, item.seen_at && ago(item.seen_at)].filter(Boolean).join(', ')}</span>
        </span>
      </button>
    </li>
  );
}

function Help({ layer }) {
  return (
    <p className="detail">
      {layer.about} From {layer.source}.
      {layer.looked_at && <> Looked at {layer.looked_at}.</>}
      {layer.partial && <> Only part of it arrived: {layer.partial}.</>}
      {layer.status === 'needs key' && (
        <> Get a free key at <a href={layer.key_url} target="_blank" rel="noreferrer">{new URL(layer.key_url).hostname}</a>, put it
          in a file called .env as {layer.key}=yourkey, and start proofmap again.</>
      )}
      {layer.status === 'no data' && <> The error was: {layer.last_error}</>}
    </p>
  );
}

export default function Layers({ layers, active, onToggle, onSelect, onClear }) {
  const [text, setText] = useState('');
  const shown = layers.filter((layer) => active.includes(layer.name) && layer.items);
  const found = text.trim().length < 2 ? [] : shown.flatMap((layer) => layer.items.filter((item) => matches(item, text)).map((item) => [layer, item]));

  return (
    <>
      <label className="search">
        Search what is on the map
        <input type="search" value={text} onChange={(change) => setText(change.target.value)} placeholder="Kenya Airways, Entebbe, cargo" />
      </label>
      {text.trim().length >= 2 && (
        <section>
          <h2>{found.length === 0 ? 'Nothing matches in the layers that are on' : `${found.length.toLocaleString()} found`}</h2>
          <ul className="events">
            {found.slice(0, LISTED).map(([layer, item]) => <ItemButton key={layer.name + item.id} layer={layer} item={item} onSelect={onSelect} />)}
          </ul>
        </section>
      )}
      {byGroup(layers.filter((layer) => layer.group !== 'Figures')).map(([group, members]) => (
        <fieldset key={group} className="layers">
          <legend>{group}</legend>
          {members.map((layer) => (
            <div key={layer.name} className="layer" style={{ '--mark': colourOf(layer) }}>
              <label>
                <input type="checkbox" checked={active.includes(layer.name)} onChange={() => onToggle(layer.name)} />
                <Icon layer={layer} />
                <span className="name">{layer.title}</span>
                <span className="detail">{active.includes(layer.name) || layer.count !== null || layer.status === 'needs key' ? layerMessage(layer) : ''}</span>
              </label>
              <details><summary>About</summary><Help layer={layer} /></details>
            </div>
          ))}
        </fieldset>
      ))}
      {active.length > 0 && <button type="button" className="back" onClick={onClear}>Turn all layers off</button>}
    </>
  );
}
