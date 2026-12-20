// Issues on any page: the page UI.  One shadow root on <html> holds all of it;
// nothing is written to the app's DOM.  content.js calls start({send, onPick}).
import {h, NOTE, pathOf, urlOf} from './dom.js'
import {css} from './styles.js'
import {describe, find, fits} from './anchor.js'
import {clipped, overlay, rectOf} from './overlay.js'
import {pick} from './picker.js'
import {dialog} from './dialog.js'
import {panel} from './panel.js'

const KEY = 'jmpdsk-notes'
// Events from the UI stop at the shadow root, so the app's handlers don't see them
const STOP = ['click', 'dblclick', 'auxclick', 'contextmenu', 'mousedown', 'mouseup', 'mousemove',
  'mouseover', 'mouseout', 'pointerdown', 'pointerup', 'pointermove', 'pointerover', 'pointerout',
  'wheel', 'touchstart', 'touchmove', 'touchend', 'keydown', 'keyup', 'keypress', 'beforeinput',
  'input', 'change', 'focusin', 'focusout', 'paste', 'copy', 'cut']
const store = globalThis.chrome?.storage?.local
const frame = () => new Promise(requestAnimationFrame)
const wait = ms => new Promise(r => setTimeout(r, ms))
const visible = r => r.width + r.height > 0 && r.bottom > 0 && r.right > 0 &&
  r.top < innerHeight && r.left < innerWidth

// The app links to an issue as <page>#jmpdsk=<ref>: its ref, taken out of the URL
function linked() {
  const parts = location.hash.slice(1).split('&'), i = parts.findIndex(s => s.startsWith('jmpdsk='))
  if (i < 0) return
  const ref = decodeURIComponent(parts.splice(i, 1)[0].slice(7)), hash = parts.join('&')
  history.replaceState(history.state, '', location.pathname + location.search + (hash && '#' + hash))
  return ref
}

export async function start({send, onPick}) {
  const ref = linked()
  document.querySelector(KEY)?.remove()  // ours, from before an extension reload
  const host = h(KEY, {style: 'all: initial; position: fixed; top: 0; left: 0; z-index: 2147483647'})
  const root = host.attachShadow({mode: 'closed'}), ui = h('div', {className: 'ui'})
  root.append(h('style', {textContent: css}), ui)
  for (const t of STOP) root.addEventListener(t, e => e.stopPropagation())

  // project: the last used, by site
  const S = {issues: [], labels: [], pins: true, corner: 'br', project: {}, error: '', outline: null, flash: null}
  Object.assign(S, (await store?.get(KEY))?.[KEY])
  const here = n => pathOf(n) === location.pathname
  const els = new Map()  // issue ref → {el, t}: found element, or null and when last tried

  function resolve(n) {
    let c = els.get(n.ref)
    if (c?.el?.isConnected && fits(c.el, n.anchor)) return c.el
    if (c && !c.el && Date.now() - c.t < 1000) return null
    els.set(n.ref, c = {el: n.anchor ? find(n.anchor) : null, t: Date.now()})
    return c.el
  }

  function warn(e) {
    S.error = e
    setTimeout(() => S.error === e && (S.error = '', pn.render()), 8000)
    pn.render()
  }

  async function call(msg) {
    const r = await send(msg)
    if (!r?.error) return r
    warn(r.error)
  }

  // Closed issues leave the list
  const upsert = n => S.issues = [...S.issues.filter(x => x.ref !== n.ref), ...n.state === 'closed' ? [] : [n]]

  // The open issues of this site; pins and the count show this page's
  let listed
  async function refresh() {
    const [r, l] = await Promise.all([call({op: 'list'}), call({op: 'labels'})])
    if (r) S.issues = (r.issues || []).filter(n => urlOf(n)?.host === location.host)  // left on its pages
    if (l) S.labels = l.labels.map(x => x.name)
    schedule()
    pn.render()
  }

  function set(k, v) {
    S[k] = v
    store?.set({[KEY]: {pins: S.pins, corner: S.corner, project: S.project}})
    schedule()
    pn.render()
  }

  // Near the pin's spot, el is on top: not covered by another element, nor clipped
  // by a scroller.  Points along its top edge, as a neighbor's wide hit area (a
  // split grip's) may cover the corner.
  const shown = (el, r) => [2, 16, r.width / 2].some(dx => {
    const x = Math.max(r.left, Math.min(r.right, innerWidth) - dx)
    const t = document.elementsFromPoint(x, Math.max(r.top, 0) + 2).find(e => e !== host)
    return !!t && (el.contains(t) || t.contains(el))
  })

  // Pins, outline and flash follow the page, batched per frame
  let queued = false, sig = ''
  const observed = new WeakSet(), ro = new ResizeObserver(() => schedule())
  const schedule = () => queued ||= (requestAnimationFrame(place), true)
  // A modal <dialog> makes the rest of the page inert and sits above any z-index:
  // the UI lives in the topmost open one, else on <html>
  function dock() {
    const to = [...document.querySelectorAll('dialog:modal')].at(-1) || document.documentElement
    if (host.parentNode !== to) to.append(host)
  }

  function place() {
    queued = false
    dock()
    if (location.pathname !== listed) {listed = location.pathname; pn.render()}
    const issues = S.issues.filter(here).sort((a, b) => (a.created || '').localeCompare(b.created || ''))
    ov.place(S.pins ? issues.map(n => {
      const el = resolve(n), r = el && clipped(el, rectOf(el, n.anchor.region))
      if (el && !observed.has(el)) {observed.add(el); ro.observe(el)}
      return r && visible(r) && shown(el, r) && {issue: n, r}
    }).filter(Boolean) : [], ns => edit(ns[0], resolve(ns[0]), false, ns))
    for (const k of ['outline', 'flash'])
      ov.box(k, S[k]?.el.isConnected && rectOf(S[k].el, S[k].region))
    const s = location.pathname + issues.map(n => n.ref + !!resolve(n)).join()
    if (s !== sig) {sig = s; pn.render()}
  }

  // Hide all but the outline, have the background capture, then record the shot; the
  // shot's {name, url}
  async function shoot(n, el) {
    const r = rectOf(el, n.anchor.region), m = 16
    const x = Math.max(0, r.left - m), y = Math.max(0, r.top - m)
    const rect = [x, y, Math.min(innerWidth, r.right + m) - x, Math.min(innerHeight, r.bottom + m) - y]
      .map(Math.round)
    if (rect[2] <= 0 || rect[3] <= 0) return
    S.outline = {el, region: n.anchor.region}
    ui.classList.add('shot')
    place()
    await frame()
    await frame()
    const s = await call({op: 'shot', ref: n.ref, name: 'element', rect, dpr: devicePixelRatio})
    ui.classList.remove('shot')
    S.outline = null
    return s
  }

  // Edit n, then the others of list (overlapping pins) as the dialog switches
  let busy = false
  async function edit(n, el = resolve(n), isNew = false, list = [n]) {
    if (busy) return
    busy = true
    let i = list.indexOf(n), step
    while (step = await open(list[i], el, isNew, list.length > 1 && [i + 1, list.length]))
      el = resolve(list[i = (i + step + list.length) % list.length])
    busy = false
    schedule()
    pn.render()
  }

  // One dialog: n's, saved; the step to switch by, if any
  async function open(n, el, isNew, nav) {
    const a = n.anchor || {}
    const crumb = [...(a.components || [])].reverse()
      .concat(a.name ? `${a.role || 'element'} "${a.name}"` : a.selector?.split(/[\s>]+/).pop() || '?')
      .join(' › ')
    S.outline = el && {el, region: a.region}
    schedule()
    if (!isNew) n = await call({op: 'get', ref: n.ref}) || n  // with its events
    const projects = (await call({op: 'projects'}))?.projects || []
    const r = await dialog(ui, n, {labels: S.labels, crumb, isNew, nav, projects,
      project: isNew ? S.project[location.host] : n.project,
      rect: el ? rectOf(el, a.region) : new DOMRect(innerWidth / 2 - 170, innerHeight / 3, 0, 0)})
    S.outline = null
    if (r && isNew) {
      if (r.fields.project) set('project', {...S.project, [location.host]: r.fields.project})
      const i = await call({op: 'new', issue: {...n, ...r.fields}})
      if (i) {
        els.set(i.ref, {el, t: Date.now()})
        upsert(i)
        // The screenshot at the end of the description
        const s = el && await shoot(i, el)
        if (s) upsert(await call({op: 'patch', ref: i.ref,
          fields: {body: (i.body ? i.body + '\n\n' : '') + `![screenshot](${s.name})`}}) || i)
      }
    } else if (r) {
      if (r.comment) await call({op: 'comment', ref: n.ref, text: r.comment})
      const i = Object.keys(r.fields).length && await call({op: 'patch', ref: n.ref, fields: r.fields})
      if (i) upsert(i)
    }
    return r?.step
  }

  async function pickNote() {
    if (busy) return
    busy = true
    const p = await pick(ui, host, ov.box)
    busy = false
    if (!p) return
    const page = {url: location.href, title: document.title, viewport: [innerWidth, innerHeight],
      dpr: devicePixelRatio}
    edit({title: '', body: '', labels: [...S.labels.includes('bug') ? ['bug'] : [], NOTE], priority: 'normal',
      anchor: {...describe(p.el, p.region), page}}, p.el, true)
  }

  let flashed
  function flash(n, el, behavior = 'smooth') {
    el.scrollIntoView({block: 'center', behavior})
    S.flash = {el, region: n.anchor.region}
    schedule()
    clearTimeout(flashed)
    flashed = setTimeout(() => {S.flash = null; schedule()}, 1500)
  }

  // From the list: scroll to and flash the element, or open its page
  function go(n) {
    if (!here(n)) return location.assign(n.anchor.page.url)
    const el = resolve(n)
    el ? flash(n, el) : edit(n, null)
  }

  // From the app's link: wait for the element while the app renders, then show it and
  // open the issue
  async function show(ref) {
    const n = await call({op: 'get', ref}), end = Date.now() + 10000
    if (!n) return
    let el
    while (n.anchor && !(el = find(n.anchor)) && Date.now() < end) await wait(250)
    if (!el) return warn(ref + ': element not found')
    els.set(ref, {el, t: Date.now()})
    flash(n, el, 'instant')
    edit(n, el)
  }

  const ov = overlay(ui)
  const pn = panel(ui, {S, here, found: n => !!resolve(n), pick: pickNote, go, edit, set, refresh})
  dock()

  onPick?.(pickNote)
  addEventListener('scroll', schedule, {capture: true, passive: true})
  addEventListener('resize', schedule)
  addEventListener('popstate', schedule)
  addEventListener('close', schedule, true)  // a dialog closed: back on <html>
  new MutationObserver(schedule).observe(document.documentElement,
    {subtree: true, childList: true, attributes: true, characterData: true})
  ro.observe(document.documentElement)
  if (ref) show(ref)
  await refresh()
}
