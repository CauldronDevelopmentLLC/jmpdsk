// 16 px line icons
const svg = d => `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" ` +
  `stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`

export default {
  info: svg('<circle cx="8" cy="8" r="6.5"/><path d="M8 7.3v4M8 4.7v.1"/>'),
  add: svg('<path d="M8 3v10M3 8h10"/>'),
  archive: svg('<path d="M2.5 4h11M6 4V2.5h4V4M4 4l.7 9.5h6.6L12 4M6.8 6.5v4.5M9.2 6.5v4.5"/>'),
  restore: svg('<path d="M2.5 8a5.5 5.5 0 1 0 1.6-3.9M2.5 2.5v3h3"/>'),
  cmd: svg('<rect x="1.5" y="1.5" width="13" height="13" rx="2"/><path d="M10 4.5 6 11.5"/>'),
  x: svg('<path d="M4 4l8 8M12 4l-8 8"/>'),
  chev: svg('<path d="M4 6l4 4 4-4"/>'),
  lock: svg('<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2"/>'),
  unlock: svg('<rect x="3" y="7" width="10" height="7" rx="1.5"/><path d="M5.5 7V5a2.5 2.5 0 0 1 4.9-.7"/>'),
  timer: svg('<circle cx="8" cy="9" r="5.5"/><path d="M8 6v3l2 1.5M6.5 1.5h3"/>'),
  doc: svg('<path d="M4 1.5h5.5L12.5 4.5v10h-8.5zM9.5 1.5v3h3"/>'),
  agent: svg('<rect x="2.5" y="4" width="11" height="9" rx="2"/><path d="M8 4V1.8M5.8 8v.5M10.2 8v.5"/>'),
}
