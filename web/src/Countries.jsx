import { useCallback, useState } from 'react';
import { layerMessage } from './layerWords.js';
import { useLayer } from './useLayers.js';

function Table({ name, children }) {
  const [layer, setLayer] = useState(null);
  const keep = useCallback((next) => setLayer(next), []);
  useLayer(name, keep);
  if (!layer) return null;
  return (
    <section>
      <h2>{layer.title}</h2>
      {layer.items.length === 0 ? <p className="detail">{layerMessage(layer)}. {layer.last_error}</p> : children(layer.items)}
      <p className="detail">{layer.about} From {layer.source}{layer.looked_at && `, ${layer.looked_at}`}. {layer.partial && `Only part of it arrived: ${layer.partial}.`}</p>
    </section>
  );
}

const plain = (items) => (
  <table>
    <tbody>
      {items.map((row) => (
        <tr key={row.name}>
          <th scope="row">{row.name}</th>
          <td>{row.value.toLocaleString()}<span className="detail">{row.unit}</span></td>
          <td>{row.change !== null && `${row.change > 0 ? '+' : ''}${row.change}%`}</td>
        </tr>
      ))}
    </tbody>
  </table>
);

export default function Countries() {
  return (
    <>
      <Table name="countries">
        {(items) => (
          <ul className="scores">
            {items.map((row) => (
              <li key={row.name}>
                <details>
                  <summary>
                    <span className="name">{row.name}</span>
                    <strong>{row.value ?? 'no score'}</strong>
                    <span className="bar" aria-hidden="true"><span style={{ width: `${row.value ?? 0}%` }} /></span>
                  </summary>
                  <p className="detail">
                    {row.value === null && 'There is too little news or no travel advice yet, so there is no score. '}
                    US travel advice: {row.advice ? `level ${row.advice} of 4` : 'not known'}. Articles this week: {row.articles.toLocaleString()}.
                  </p>
                  <ul className="detail">
                    {Object.entries(row.parts).map(([part, value]) => (
                      <li key={part}>{part}: {value === null ? 'not enough news' : `${Math.round(value)} of 100`}</li>
                    ))}
                  </ul>
                </details>
              </li>
            ))}
          </ul>
        )}
      </Table>
      <Table name="currencies">{plain}</Table>
      <Table name="prices">{plain}</Table>
      <Table name="space_weather">{plain}</Table>
    </>
  );
}
