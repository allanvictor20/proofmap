// Small shapes for each layer, drawn on a 24 by 24 grid.

export const ICONS = {
  aircraft: 'M12 2l1.8 7.5L22 14v2l-8.2-2.2-.6 5 2.3 1.7V22L12 21l-3.5 1v-1.5l2.3-1.7-.6-5L2 16v-2l8.2-4.5z',
  jamming: 'M4 4l16 16M20 4L4 20',
  satellites: 'M9 9h6v6H9zM2 8h5v8H2zM17 8h5v8h-5zM12 15v5',
  ships: 'M12 2l4 6v11l-4 3-4-3V8z',
  fishing: 'M2 12c5-7 11-7 15 0l5-4v8l-5-4c-4 7-10 7-15 0z',
  conflict: 'M12 1l2.6 7L22 6l-4.500 6L22 18l-7.400-2L12 23l-2.600-7L2 18l4.500-6L2 6l7.400 2z',
  protests: 'M3 9v6h4l9 5V4L7 9zM19 8c2 2 2 6 0 8',
  crackdowns: 'M12 2l8 3v6c0 5-3 9-8 11-5-2-8-6-8-11V5z',
  headlines: 'M3 4h18v16H3zM6 8h12M6 12h12M6 16h7',
  telegram: 'M2 11L22 3l-4 18-6-5-3 4-1-6z',
  battles: 'M12 3a7 7 0 0 1 4 13v4H8v-4a7 7 0 0 1 4-13z',
  internet: 'M12 19h.01M8 15c2-2 6-2 8 0M4 11c4-5 12-5 16 0M3 3l18 18',
  outages: 'M12 3v9M7 6a8 8 0 1 0 10 0',
  cyber: 'M4 4h16v6H4zM4 14h16v6H4zM7 7h.01M7 17h.01',
  disasters: 'M12 3l10 18H2zM12 10v5M12 18h.01',
  air: 'M2 9h12a3 3 0 1 0-3-3M2 14h16a3 3 0 1 1-3 3',
  displaced: 'M12 7a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5zM7 21l3-6V9h4l4 4M14 21l-1-6',
  water: 'M12 2c5 7 7 10 7 13a7 7 0 0 1-14 0c0-3 2-6 7-13z',
  power: 'M13 2L5 14h6l-1 8 9-13h-6z',
  bases: 'M12 2l3 7h7l-5.500 4.500 2 7.500L12 16.500 5.500 21l2-7.500L2 9h7z',
  airports: 'M4 20h16M12 3v10M7 8l5 5 5-5',
  ports_and_mines: 'M12 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM12 7v14M4 13c0 5 4 8 8 8s8-3 8-8M8 11h8',
  pipelines: 'M3 9h18v6H3zM8 6v12M16 6v12',
  cables: 'M2 12c4-8 6 8 10 0s6 8 10 0',
  data_centres: 'M5 3h14v18H5zM8 8h8M8 13h8M8 18h.01',
  tech_hubs: 'M9 18h6M10 21h4M12 3a6 6 0 0 1 3 11v1H9v-1a6 6 0 0 1 3-11z',
  radio: 'M4 9h16v11H4zM6 9l11-6M9 15h.01M14 13h3M14 16h3',
  receivers: 'M12 13v8M12 11h.01M8 7c-2 2-2 6 0 8M16 7c2 2 2 6 0 8M5 4C1 8 1 14 5 18M19 4c4 4 4 10 0 14',
  cameras: 'M3 7h12v10H3zM15 10l6-3v10l-6-3z',
};

// Layers that are drawn as solid shapes. The rest are outlines.
export const SOLID = ['aircraft', 'ships', 'conflict', 'power', 'bases', 'water', 'telegram'];

const GROUP_COLOURS = {
  'Moving now': '#4b3a9b',
  'Conflict and politics': '#a0123c',
  'Internet and cyber': '#00617d',
  'Nature and health': '#2b6b33',
  Infrastructure: '#4a5561',
  'Listen and watch': '#94500a',
};
// Some items need to stand out from the others in their layer.
const ITEM_COLOURS = {
  aircraft: { emergency: '#c40000', military: '#1f2a1c', police: '#0a4f9c', government: '#8a5a00', drone: '#1f2a1c', medical: '#c40000' },
  ships: { military: '#1f2a1c', tanker: '#8a2f00', fishing: '#2b6b33', passenger: '#0a4f9c' },
  satellites: { spy: '#a0123c', military: '#1f2a1c' },
  air: { good: '#2b6b33', moderate: '#8a6d00', 'unhealthy for some': '#b35400', unhealthy: '#b5301a', 'very unhealthy': '#7a2a86', hazardous: '#5c0a1e' },
  internet: { over: '#6b7780' },
};

export function colourOf(layer, item) {
  return ITEM_COLOURS[layer.name]?.[item?.subtype] ?? GROUP_COLOURS[layer.group] ?? '#1b2e2b';
}

export function iconMarkup(name, turn = 0) {
  const solid = SOLID.includes(name);
  return `<svg viewBox="0 0 24 24" aria-hidden="true"${turn ? ` style="transform:rotate(${Math.round(turn)}deg)"` : ''}>`
    + `<path d="${ICONS[name] ?? 'M6 6h12v12H6z'}" class="${solid ? 'solid' : 'outline'}"/></svg>`;
}
