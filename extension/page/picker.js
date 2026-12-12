// Pick mode: a layer over the page takes every pointer event, so the app sees
// none.  The element under the pointer snaps up to a meaningful one; [ ] walk to
// the parent and child, the wheel scrolls, a drag marks a region, Esc leaves.
import {h} from './dom.js'
import {label, snap, whole} from './anchor.js'

// Resolves {el, region} or null; box(name, rect, text) draws the outlines
export function pick(ui, host, box) {
  return new Promise(resolve => {
    let raw, el, up = [], drag
    const layer = h('div', {className: 'layer'},
      h('div', {className: 'hint', textContent: 'Pick an element · [ ]: parent, child · drag: region · Esc'}))
    const draw = () => {
      box('hl', el && el.getBoundingClientRect(), el && label(el))
      box('region', drag?.r)
    }
    const set = e => {el = e; draw()}
    const under = (x, y) => document.elementsFromPoint(x, y).find(e => e !== host)

    function walk(d) {
      if (!el) return
      if (d < 0) {
        const p = el.parentElement
        if (p && !whole(p)) {up.push(el); set(p)}
      } else if (up.length) set(up.pop())
      else {  // one step down toward the element under the pointer
        let c = raw
        while (c && c.parentElement !== el) c = c.parentElement
        if (c) set(c)
      }
    }

    layer.onpointermove = e => {
      if (drag && el) {
        const r = el.getBoundingClientRect(), cl = (v, a, b) => Math.max(a, Math.min(b, v))
        const x0 = cl(drag.x, r.left, r.right), y0 = cl(drag.y, r.top, r.bottom)
        const x1 = cl(e.clientX, r.left, r.right), y1 = cl(e.clientY, r.top, r.bottom)
        if (Math.abs(x1 - x0) + Math.abs(y1 - y0) > 6)
          drag.r = new DOMRect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0))
        return draw()
      }
      hover(e.clientX, e.clientY)
    }
    function hover(x, y) {
      const r = under(x, y)
      if (r && r !== raw) {raw = r; up = []; set(snap(r))}
    }
    layer.onpointerdown = e => {
      e.preventDefault()
      layer.setPointerCapture(e.pointerId)
      if (!el) layer.onpointermove(e)
      drag = {x: e.clientX, y: e.clientY}
    }
    layer.onpointerup = () => {
      const d = drag?.r, r = el?.getBoundingClientRect()
      drag = null
      if (!el) return
      done({el, region: d && r.width && r.height ? [(d.x - r.x) / r.width, (d.y - r.y) / r.height,
        d.width / r.width, d.height / r.height].map(v => +v.toFixed(3)) : null})
    }
    // The layer would swallow the wheel: scroll the nearest scroller under it
    layer.onwheel = e => {
      e.preventDefault()
      let s = under(e.clientX, e.clientY)
      while (s && !(s.scrollHeight > s.clientHeight && /auto|scroll/.test(getComputedStyle(s).overflowY)))
        s = s.parentElement
      ;(s || document.scrollingElement).scrollBy(e.deltaX, e.deltaY)
      requestAnimationFrame(() => {if (!drag) {hover(e.clientX, e.clientY); draw()}})
    }
    layer.oncontextmenu = e => e.preventDefault()
    const key = e => {
      if (e.key === 'Escape') done(null)
      else if (e.key === '[' || e.key === ']') walk(e.key === '[' ? -1 : 1)
      else return
      e.preventDefault()
      e.stopImmediatePropagation()
    }
    function done(v) {
      removeEventListener('keydown', key, true)
      layer.remove()
      box('hl')
      box('region')
      resolve(v)
    }
    addEventListener('keydown', key, true)
    ui.append(layer)
  })
}
