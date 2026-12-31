import { useEffect, useRef } from 'react';
import { ago, coordinates, headline, onMap, safeLink } from './words.js';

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

function NotCounted({ title, reports }) {
  if (reports.length === 0) return null;
  return (
    <details>
      <summary>Not counted: {title}</summary>
      <ul>{reports.map((report) => <Report key={report.id} report={report} />)}</ul>
    </details>
  );
}

export default function EvidenceCard({ event, onClose, children }) {
  const title = useRef(null);
  useEffect(() => title.current.focus(), [event.id]);

  return (
    <article className={`card ${event.kind}`}>
      <button type="button" className="back" onClick={onClose}>Back to all events</button>
      <h2 ref={title} tabIndex={-1}>{headline(event)}</h2>
      <p className="detail">
        {event.place && <>{event.place}<br /></>}
        {onMap(event)
          ? <>{coordinates(event.latitude, event.longitude)}, last seen {ago(event.last_seen)}</>
          : <>Last report {ago(event.last_seen)}. It may affect only part of the country, so it is not on the map.</>}
      </p>
      {event.kind === 'outbreak' && (
        <p className="advice">This is not medical advice. Follow your ministry of health.</p>
      )}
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
      <NotCounted title={`${event.copy_count} repeated or copied`} reports={event.copies} />
      <NotCounted title={`${event.set_aside.length} set aside, because it may be luck`} reports={event.set_aside} />
      {children}
    </article>
  );
}
