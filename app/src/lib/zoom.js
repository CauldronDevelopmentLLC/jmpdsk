// Tab zoom: the browser's zoom keys (Ctrl/Cmd with =, +, - or 0) and
// Ctrl+wheel zoom a tab instead of the page.  Keys zoom the active tab, the
// wheel the tab under the pointer; in a same-origin frame, the frame's tab;
// a sandboxed page tells its own (PageFrame.vue).
// The browser's menu still zooms the page.
const STEPS = [.5, .67, .75, .8, .9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3]
const KEYS = {'=': 1, '+': 1, '-': -1, '_': -1, '0': 0}

// The next step from z in direction d (0: back to 1)
export const zoomStep = (z = 1, d) => !d ? 1
  : (d > 0 ? STEPS.find(s => s > z + .01) : STEPS.findLast(s => s < z - .01)) ?? z
export function zoomTab(t, d) {  // t.zoom: unset at 100%
  const z = zoomStep(t.zoom, d)
  if (z === 1) delete t.zoom
  else t.zoom = z
}
export const pct = z => Math.round((z || 1) * 100) + '%'

// Take over the zoom keys and wheel in win.  tabAt(el) returns the tab (any
// object with a zoom) holding element el of the app's page, or for null, the
// active tab.
function listen(win, tabAt) {
  const frame = win.frameElement
  const zoom = (e, el, d) => {
    e.preventDefault()
    const t = tabAt(el)
    if (t) zoomTab(t, d)
  }
  win.addEventListener('keydown', e => {
    const d = KEYS[e.key]
    if ((e.ctrlKey || e.metaKey) && !e.altKey && d !== undefined) zoom(e, frame, d)
  })
  win.addEventListener('wheel', e => e.ctrlKey && e.deltaY && zoom(e, frame || e.target, -Math.sign(e.deltaY)),
    {passive: false})
}

let tabOf
export function zoomFrame(frame, d) {  // the tab holding frame
  const t = tabOf?.(frame)
  if (t) zoomTab(t, d)
}

// The page and each same-origin frame as it loads (a frame's events don't reach the page)
export function zoomKeys(tabAt) {
  tabOf = tabAt
  listen(window, tabAt)
  document.addEventListener('load', e => {
    if (e.target.tagName === 'IFRAME') try {listen(e.target.contentWindow, tabAt)} catch {}
  }, true)
}
