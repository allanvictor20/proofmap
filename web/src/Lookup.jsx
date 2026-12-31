import { useState } from 'react';

export default function Lookup() {
  const [text, setText] = useState('');
  const [answer, setAnswer] = useState(null);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);

  async function search(event) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    setAnswer(null);
    try {
      const response = await fetch(`/api/lookup?q=${encodeURIComponent(text)}`);
      const body = await response.json();
      if (response.ok) setAnswer(body);
      else setProblem(body.detail);
    } catch {
      setProblem('Can’t reach the proofmap server.');
    }
    setBusy(false);
  }

  return (
    <>
      <form onSubmit={search}>
        <label className="search">
          Website, internet address, or a name to check for sanctions
          <input type="search" value={text} onChange={(change) => setText(change.target.value)} placeholder="mak.ac.ug" />
        </label>
        <button type="submit" className="back" disabled={busy || text.trim().length < 3}>{busy ? 'Looking up' : 'Look up'}</button>
      </form>
      <div aria-live="polite">
        {problem && <p className="advice">{problem}</p>}
        {answer && (
          <section>
            <h2>{answer.asked}</h2>
            <dl>
              {Object.entries(answer.found).map(([name, value]) => (
                <div key={name}><dt>{name}</dt><dd>{Array.isArray(value) ? value.map((line) => <div key={line}>{line}</div>) : value}</dd></div>
              ))}
            </dl>
            {answer.matches.length > 0 && (
              <ul className="events">
                {answer.matches.map((match) => (
                  <li key={match.url} className="match">
                    <a href={match.url} target="_blank" rel="noreferrer">{match.name}</a>
                    <span className="detail">{match.about}. {match.why}</span>
                  </li>
                ))}
              </ul>
            )}
            {answer.note && <p className="advice">{answer.note}</p>}
            {answer.failed.length > 0 && <p className="detail">No answer from: {answer.failed.join(', ')}.</p>}
          </section>
        )}
      </div>
      <p className="detail">Lookups ask public registries. They never contact the site itself.</p>
    </>
  );
}
