import L from 'leaflet';
import { useEffect, useRef } from 'react';
import { FILL, headline, isFaint, onMap, where } from './words.js';

const COLOURS = { fire: '#b5301a', earthquake: '#35459c', flood: '#0f6d7a', landslide: '#74501f', storm: '#8a2f74', volcano: '#c25a00' };

export default function EventMap({ events, region, selectedId, onSelect }) {
  const box = useRef(null);
  const map = useRef(null);
  const marks = useRef(null);
  const regionShown = useRef(false);

  useEffect(() => {
    const created = L.map(box.current, { preferCanvas: true, center: [1.4, 34], zoom: 6 });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(created);
    marks.current = L.layerGroup().addTo(created);
    map.current = created;
    return () => {
      created.remove();
      regionShown.current = false;
    };
  }, []);

  // Outline the area we watch. Beyond it, an empty map means nothing.
  useEffect(() => {
    if (!region || regionShown.current) return;
    regionShown.current = true;
    L.rectangle([[region.south, region.west], [region.north, region.east]], {
      color: '#1b2e2b', weight: 1.5, dashArray: '6 6', fill: false, interactive: false,
    }).addTo(map.current);
  }, [region]);

  useEffect(() => {
    marks.current.clearLayers();
    // Draw the surest last, so they sit on top of a crowd of weak ones.
    for (const event of events.filter(onMap).reverse()) {
      const selected = event.id === selectedId;
      const faint = isFaint(event) && !selected;
      const mark = L.circleMarker([event.latitude, event.longitude], {
        radius: selected ? 13 : faint ? 3 : 8,
        color: COLOURS[event.kind] ?? '#1b2e2b',
        weight: selected ? 5 : faint ? 1 : 2.5,
        opacity: event.is_old ? 0.45 : faint ? 0.7 : 1,
        fillOpacity: FILL[event.confidence] * (event.is_old ? 0.45 : 1),
      });
      mark.bindTooltip(document.createTextNode(`${headline(event)}, ${where(event)}`)).on('click', () => onSelect(event.id));
      mark.addTo(marks.current);
      if (selected) mark.bringToFront();
    }
  }, [events, selectedId, onSelect]);

  // Bring an event chosen from the list into view.
  useEffect(() => {
    const event = events.find((item) => item.id === selectedId);
    if (event && onMap(event)) map.current.panInside([event.latitude, event.longitude], { padding: [60, 60] });
  }, [selectedId]);

  return <div ref={box} className="map" aria-label="Map of events. The same events are listed beside it." />;
}
