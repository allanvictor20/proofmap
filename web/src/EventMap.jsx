import L from 'leaflet';
import { useEffect, useRef, useState } from 'react';
import { colourOf, iconMarkup } from './icons.js';
import { cluster, countByLayer, MOVING, readSaved, save } from './layerWords.js';
import { FILL, headline, isFaint, onMap, where } from './words.js';

const COLOURS = { fire: '#b5301a', earthquake: '#35459c', flood: '#0f6d7a', landslide: '#74501f', storm: '#8a2f74', volcano: '#c25a00' };
const NASA = 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best';
const NASA_CREDIT = 'Imagery from <a href="https://earthdata.nasa.gov/gibs">NASA GIBS</a>';
const yesterday = () => new Date(Date.now() - 86_400_000).toISOString().slice(0, 10); // today's picture is not finished

const BACKGROUNDS = {
  map: ['Street map', () => L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' })],
  photo: ['Satellite photo, yesterday', () => L.tileLayer(
    `${NASA}/VIIRS_NOAA20_CorrectedReflectance_TrueColor/default/${yesterday()}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`,
    { maxNativeZoom: 9, maxZoom: 18, attribution: NASA_CREDIT })],
  night: ['Lights at night, 2016', () => L.tileLayer(
    `${NASA}/VIIRS_Black_Marble/default/2016-01-01/GoogleMapsCompatible_Level8/{z}/{y}/{x}.png`,
    { maxNativeZoom: 8, maxZoom: 18, attribution: NASA_CREDIT })],
};
const RAIN = () => L.tileLayer(`${NASA}/IMERG_Precipitation_Rate/default/GoogleMapsCompatible_Level6/{z}/{y}/{x}.png`,
  { maxNativeZoom: 6, maxZoom: 18, opacity: 0.6, zIndex: 5, attribution: NASA_CREDIT });

const LINES = ['cables', 'pipelines', 'jamming'];
const CLOSEST = 13; // beyond this zoom, marks still together open as a list

function pinIcon(layer, item, selected) {
  const turn = MOVING.includes(layer.name) && item.heading !== null ? item.heading : 0;
  const bare = layer.name === 'aircraft' || layer.name === 'ships';
  return L.divIcon({
    className: `pin${selected ? ' chosen' : ''}${bare ? ' bare' : ''}`,
    iconSize: [22, 22],
    html: `<span style="--mark:${colourOf(layer, item)}">${iconMarkup(layer.name, turn)}</span>`,
  });
}

// A square with a number, and a strip that shows which groups of layers are inside.
function clusterIcon(pins) {
  const size = pins.length < 10 ? 28 : pins.length < 50 ? 34 : 42;
  const strip = countByLayer(pins).map(([layer, count]) => `<i style="flex:${count};background:${colourOf(layer)}"></i>`).join('');
  return L.divIcon({ className: 'cluster', iconSize: [size, size], html: `<b>${pins.length}</b><span>${strip}</span>` });
}

export default function EventMap({ events, layers, region, selectedId, selectedItem, onSelect, onSelectItem, onSelectStack }) {
  const box = useRef(null);
  const map = useRef(null);
  const marks = useRef(null);
  const drawn = useRef(new Map());
  const regionShown = useRef(false);
  const handlers = useRef({});
  handlers.current = { onSelect, onSelectItem, onSelectStack };
  const [background, setBackground] = useState(() => readSaved('background', 'map'));
  const [rain, setRain] = useState(false);
  const [zoom, setZoom] = useState(6);

  useEffect(() => {
    const created = L.map(box.current, { preferCanvas: true, center: [1.4, 34], zoom: 6, worldCopyJump: true });
    marks.current = L.layerGroup().addTo(created);
    map.current = created;
    created.on('zoomend', () => setZoom(created.getZoom()));
    return () => {
      created.remove();
      regionShown.current = false;
      drawn.current.clear();
    };
  }, []);

  useEffect(() => {
    save('background', background);
    const tiles = (BACKGROUNDS[background] ?? BACKGROUNDS.map)[1]().addTo(map.current);
    return () => { tiles.remove(); };
  }, [background]);

  useEffect(() => {
    if (!rain) return undefined;
    const tiles = RAIN().addTo(map.current);
    return () => { tiles.remove(); };
  }, [rain]);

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
      mark.bindTooltip(document.createTextNode(`${headline(event)}, ${where(event)}`)).on('click', () => handlers.current.onSelect(event.id));
      mark.addTo(marks.current);
      if (selected) mark.bringToFront();
    }
  }, [events, selectedId]);

  // Lines and moving things are never joined. Draw a layer again only when it changed.
  useEffect(() => {
    for (const [name, old] of drawn.current) {
      if (!layers.some((layer) => layer.name === name)) {
        old.group.remove();
        drawn.current.delete(name);
      }
    }
    for (const layer of layers) {
      if (!LINES.includes(layer.name) && !MOVING.includes(layer.name)) continue;
      const chosen = selectedItem?.layer === layer.name ? selectedItem.id : null;
      const old = drawn.current.get(layer.name);
      if (old && old.items === layer.items && old.chosen === chosen) continue;
      const group = L.layerGroup();
      for (const item of layer.items) {
        const selected = item.id === chosen;
        const open = () => handlers.current.onSelectItem(layer.name, item.id);
        if (item.path) {
          L[layer.name === 'jamming' ? 'polygon' : 'polyline'](item.path, {
            color: colourOf(layer, item), weight: selected ? 5 : 2, opacity: selected ? 1 : 0.6, fillOpacity: 0.2,
            dashArray: item.subtype === 'planned' ? '6 6' : null,
          }).bindTooltip(document.createTextNode(item.name)).on('click', open).addTo(group);
        } else {
          L.marker([item.latitude, item.longitude], {
            title: item.name, alt: item.name, keyboard: false, zIndexOffset: selected ? 2000 : 1000,
            icon: pinIcon(layer, item, selected),
          }).on('click', open).addTo(group);
        }
      }
      group.addTo(map.current);
      old?.group.remove();
      drawn.current.set(layer.name, { group, items: layer.items, chosen });
    }
  }, [layers, selectedItem]);

  // Everything that stands still is joined with its neighbours until you zoom in.
  useEffect(() => {
    const group = L.layerGroup();
    const still = layers.filter((layer) => !LINES.includes(layer.name) && !MOVING.includes(layer.name));
    const pins = [];
    for (const layer of still) {
      for (const item of layer.items) {
        if (item.latitude === null) continue;
        if (selectedItem?.layer === layer.name && selectedItem.id === item.id) {
          L.marker([item.latitude, item.longitude], { title: item.name, alt: item.name, keyboard: false, zIndexOffset: 2000, icon: pinIcon(layer, item, true) }).addTo(group);
        } else pins.push({ layer, item });
      }
    }
    for (const { pins: together, latitude, longitude } of cluster(pins, (item) => map.current.project([item.latitude, item.longitude], zoom))) {
      const [{ layer, item }] = together;
      const single = together.length === 1;
      const tip = single ? item.name : countByLayer(together).slice(0, 5).map(([one, count]) => `${one.title}: ${count}`).join('\n');
      const open = () => {
        if (single) {
          handlers.current.onSelectItem(layer.name, item.id);
          return;
        }
        const bounds = L.latLngBounds(together.map((pin) => [pin.item.latitude, pin.item.longitude]));
        const closer = Math.min(map.current.getBoundsZoom(bounds, false, L.point(80, 80)), CLOSEST);
        const oneSpot = bounds.getSouthWest().distanceTo(bounds.getNorthEast()) < 300;
        if (!oneSpot && zoom < CLOSEST) map.current.setView(bounds.getCenter(), Math.max(closer, zoom + 1));
        else handlers.current.onSelectStack(together.map((pin) => ({ layer: pin.layer.name, id: pin.item.id })));
      };
      L.marker([latitude, longitude], { title: tip, alt: tip, keyboard: false, icon: single ? pinIcon(layer, item, false) : clusterIcon(together) })
        .on('click', open).addTo(group);
    }
    group.addTo(map.current);
    return () => { group.remove(); };
  }, [layers, selectedItem, zoom]);

  // Bring a choice from the list into view.
  useEffect(() => {
    const event = events.find((item) => item.id === selectedId);
    if (event && onMap(event)) map.current.panInside([event.latitude, event.longitude], { padding: [60, 60] });
  }, [selectedId]);
  useEffect(() => {
    const item = layers.find((layer) => layer.name === selectedItem?.layer)?.items?.find((one) => one.id === selectedItem.id);
    if (item) map.current.panInside([item.latitude, item.longitude], { padding: [60, 60] });
  }, [selectedItem]);

  return (
    <div className="mapbox">
      <div ref={box} className={`map ${background}`} aria-label="Map of events and layers. The same items are listed beside it." />
      <div className="background">
        <label>
          Background{' '}
          <select value={background} onChange={(change) => setBackground(change.target.value)}>
            {Object.entries(BACKGROUNDS).map(([key, [label]]) => <option key={key} value={key}>{label}</option>)}
          </select>
        </label>
        <label><input type="checkbox" checked={rain} onChange={() => setRain(!rain)} /> Rain seen from space</label>
      </div>
    </div>
  );
}
