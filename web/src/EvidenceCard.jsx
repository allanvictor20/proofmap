import { useEffect, useRef } from 'react';
import { ago, headline, place, safeLink } from './words.js';

function Points({ title, items }) {
  if (items.length === 0) return null;
  return (
    <section>
      <h3>{title}</h3>
      <ul>{items.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>
  );
}

function Report({ report }) {
  const link = safeLink(report.url);
  return (
    <li>
      {report.title}
      <span className="detail">
        {report.source}, <time dateTime={report.observed_at}>{new Date(report.observed_at).toLocaleString()}</time>
        {link && <> <a href={link} target="_blank" rel="noreferrer">Open source</a></>}
      </span>
    </li>
  );
}

export default function EvidenceCard({ event, onClose }) {
  const title = useRef(null);
  useEffect(() => title.current.focus(), [event.id]);

  return (
    <article className={`card ${event.kind}`}>
      <button type="button" className="back" onClick={onClose}>Back to all events</button>
      <h2 ref={title} tabIndex={-1}>{headline(event)}</h2>
      <p className="detail">
        Last seen {ago(event.last_seen)}, at {place(event.latitude, event.longitude)}
      </p>
      <p className="confidence">
        <span className={`meter ${event.confidence}`} aria-hidden="true" />
        Confidence: <strong>{event.confidence}</strong>
      </p>

      <Points title="How we know" items={event.reasons} />
      <Points title="What else it could be" items={event.other_explanations} />
      <Points title="What is missing" items={event.missing} />

      <section>
        <h3>The evidence</h3>
        <ul>{event.independent_reports.map((report) => <Report key={report.id} report={report} />)}</ul>
      </section>
      {event.copies.length > 0 && (
        <details>
          <summary>{event.copies.length} repeated or copied, not counted</summary>
          <ul>{event.copies.slice(0, 50).map((report) => <Report key={report.id} report={report} />)}</ul>
        </details>
      )}
    </article>
  );
}
