// Fixed overlay: outline boxes with labels, and pins.  Placed from viewport rects;
// only the pins take pointer events.
import {h, rank} from './dom.js'

const NEAR = 16  // px: pins closer than this merge

// el's rect, or the region's inside it ([x, y, w, h] fractions)
export function rectOf(el, region) {
  const r = el.getBoundingClientRect()
  if (!region) return r
  const [x, y, w, hh] = region
  return new DOMRect(r.x + x * r.width, r.y + y * r.height, w * r.width, hh * r.height)
}

// The part of r (el's) that shows: cut to the viewport and to each ancestor
// that clips its overflow, across shadow roots, below <body> (its overflow may
// be the viewport's) and up to a fixed element (it escapes those above); null
// when none of it shows
export function clipped(el, r) {
  let x0 = Math.max(r.left, 0), y0 = Math.max(r.top, 0)
  let x1 = Math.min(r.right, innerWidth), y1 = Math.min(r.bottom, innerHeight)
  for (let e = el; getComputedStyle(e).position !== 'fixed' && (e = e.parentElement || e.getRootNode().host) &&
      e !== document.body && e !== document.documentElement;) {
    const s = getComputedStyle(e), b = e.getBoundingClientRect()
    const l = b.left + e.clientLeft, t = b.top + e.clientTop  // inside the borders, scrollbars excluded
    if (s.overflowX !== 'visible') {x0 = Math.max(x0, l); x1 = Math.min(x1, l + e.clientWidth)}
    if (s.overflowY !== 'visible') {y0 = Math.max(y0, t); y1 = Math.min(y1, t + e.clientHeight)}
  }
  return x0 <= x1 && y0 <= y1 ? new DOMRect(x0, y0, x1 - x0, y1 - y0) : null
}

const px = (el, r) => Object.assign(el.style,
  {left: r.x + 'px', top: r.y + 'px', width: r.width + 'px', height: r.height + 'px'})

export function overlay(ui) {
  const layer = h('div', {className: 'overlay'}), boxes = {}, pins = new Map()
  ui.append(layer)

  // Show box name at rect r, with a label; no rect hides it
  function box(name, r, text) {
    let b = boxes[name]
    if (!r) return b && (b.box.remove(), b.tag.remove(), delete boxes[name])
    b ||= boxes[name] = {box: h('div', {className: 'box ' + name}), tag: h('div', {className: 'tag'})}
    layer.append(b.box)
    px(b.box, r)
    if (!text) return b.tag.remove()
    b.tag.textContent = text
    layer.append(b.tag)
    const top = r.y > 24 ? r.y - 22 : Math.min(innerHeight - 22, r.bottom + 4)
    Object.assign(b.tag.style, {left: Math.max(0, Math.min(r.x, innerWidth - b.tag.offsetWidth)) + 'px', top: top + 'px'})
  }

  // One pin per {issue, r} at the rect's top right, clamped to the viewport.  Pins that
  // overlap or nearly do merge into the first one's, which shows their count and opens
  // all of them; its color is the highest priority's
  function place(list, open) {
    const groups = [], keep = new Set()
    for (const {issue: n, r} of list) {
      const x = Math.max(0, Math.min(innerWidth - 12, r.right - 6))
      const y = Math.max(0, Math.min(innerHeight - 12, r.top - 6))
      const g = groups.find(g => Math.abs(g.x - x) < NEAR && Math.abs(g.y - y) < NEAR)
      g ? g.ns.push(n) : groups.push({x, y, ns: [n]})
    }
    for (const {x, y, ns} of groups) {
      const n = ns.reduce((a, b) => rank(b) < rank(a) ? b : a)
      keep.add(ns[0].ref)
      let p = pins.get(ns[0].ref)
      if (!p) pins.set(ns[0].ref, p = layer.appendChild(h('button', {className: 'pin'})))
      p.className = `pin ${n.priority} ${n.status}`
      p.title = ns.map(n => n.title).join('\n')
      ns.length > 1 ? p.dataset.n = ns.length : delete p.dataset.n
      p.onclick = () => open(ns)
      p.style.left = x + 'px'
      p.style.top = y + 'px'
    }
    for (const [ref, p] of pins) if (!keep.has(ref)) {p.remove(); pins.delete(ref)}
  }

  return {box, place}
}
