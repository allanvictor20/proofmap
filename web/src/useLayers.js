import { useEffect, useState } from 'react';
import { FIRST_LAYERS, readSaved, save } from './layerWords.js';

async function getJson(address) {
  const response = await fetch(address);
  if (!response.ok) throw new Error(`The server answered ${response.status}`);
  return response.json();
}

// Runs "task" now, then again after as many seconds as it returns.
function repeat(task) {
  let timer;
  let active = true;
  async function run() {
    let seconds = 15;
    try {
      seconds = await task(() => active);
    } catch {
      // Keep what is on the page, and try again soon.
    }
    if (active) timer = setTimeout(run, seconds * 1000);
  }
  run();
  return () => {
    active = false;
    clearTimeout(timer);
  };
}

export function useLayer(name, onData) {
  useEffect(() => repeat(async (isActive) => {
    const layer = await getJson(`/api/layers/${name}`);
    if (isActive()) onData(layer);
    return layer.status === 'loading' ? 3 : Math.min(Math.max(layer.refresh_seconds, 20), 60);
  }), [name, onData]);
}

export function useLayers() {
  const [catalogue, setCatalogue] = useState([]);
  const [active, setActive] = useState(() => readSaved('layers', FIRST_LAYERS));
  const [data, setData] = useState({});

  useEffect(() => repeat(async (isActive) => {
    const layers = await getJson('/api/layers');
    if (isActive()) setCatalogue(layers);
    return 60;
  }), []);

  useEffect(() => save('layers', active), [active]);

  const wanted = active.join();
  useEffect(() => {
    const stops = active.map((name) => repeat(async (isActive) => {
      const layer = await getJson(`/api/layers/${name}`);
      if (isActive()) setData((now) => ({ ...now, [name]: layer }));
      if (layer.status === 'needs key') return 3600;
      return layer.status === 'loading' ? 3 : Math.min(Math.max(layer.refresh_seconds, 20), 60);
    }));
    return () => stops.forEach((stop) => stop());
  }, [wanted]);

  const toggle = (name) => setActive((now) => (now.includes(name) ? now.filter((n) => n !== name) : [...now, name]));
  // The newest of the two answers, because a layer in use is asked about more often.
  const layers = catalogue.map((layer) => (active.includes(layer.name) && data[layer.name] ? { ...layer, ...data[layer.name] } : layer));
  return { layers, active, toggle, setActive };
}
