// Anchors: what a note records about its element, and finding that element again
const CONTROL = 'a[href],button,input,select,textarea,summary,[contenteditable=""],[contenteditable=true]'
const MARKED = CONTROL + ',canvas,video,[role],[aria-label],[id],[data-testid]'
const HEADING = 'h1,h2,h3,h4,h5,h6,legend,caption,[role=heading]'
const ROLES = {a: 'link', button: 'button', select: 'combobox', textarea: 'textbox', img: 'img',
  nav: 'navigation', main: 'main', dialog: 'dialog', ul: 'list', ol: 'list', li: 'listitem',
  table: 'table', form: 'form', summary: 'button', progress: 'progressbar'}
const INPUTS = {checkbox: 'checkbox', radio: 'radio', range: 'slider', button: 'button',
  submit: 'button', reset: 'button', number: 'spinbutton', search: 'searchbox'}
const NAMED_BY_TEXT = /^(button|link|tab|menuitem|option|heading|checkbox|radio|listitem)$/

const clip = (s, n = 80) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n)
const same = (a, b) => JSON.stringify(a || []) === JSON.stringify(b || [])

// Vue components of el, innermost first, and the innermost file, from the main-world probe
export function probe(el) {
  let r = {}
  const on = e => {try {r = JSON.parse(e.detail)} catch {}}
  document.addEventListener('jmpdsk-notes:component', on)
  el.dispatchEvent(new CustomEvent('jmpdsk-notes:probe', {bubbles: true, composed: true}))
  document.removeEventListener('jmpdsk-notes:component', on)
  return {components: r.components || [], file: r.file || null}
}

export function roleOf(el) {
  const t = el.localName
  return el.getAttribute('role') || (t === 'input' ? INPUTS[el.type] || 'textbox' :
    /^h[1-6]$/.test(t) ? 'heading' : t === 'a' && !el.hasAttribute('href') ? '' : ROLES[t] || '')
}

const labelled = el => el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')
  ?.split(/\s+/).map(id => document.getElementById(id)?.textContent).join(' ')

export const textOf = el => clip(el.innerText ?? el.textContent)

export const nameOf = el => clip(labelled(el) ||
  (el.labels ? [...el.labels].map(l => l.innerText).join(' ') : '') ||
  el.getAttribute('alt') || el.getAttribute('title') || el.getAttribute('placeholder') ||
  (NAMED_BY_TEXT.test(roleOf(el)) ? textOf(el) : ''))

// The nearest group label or preceding heading
export function contextOf(el) {
  for (let a = el.parentElement; a && a !== document.documentElement; a = a.parentElement) {
    const h = [...a.querySelectorAll(HEADING)].filter(h => !h.contains(el) && h.checkVisibility() &&
      h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING).pop()
    const s = clip(labelled(a) || h?.innerText)
    if (s) return s
  }
  return ''
}

// Selector parts skip hashed and state classes, and generated ids
const STATE = /^(is-|has-)|^(active|selected|open|hover|focus|focused|disabled|checked|expanded|visible|hidden|show)$/
const hashed = s => /^(css|sc|jsx|svelte|emotion)-/.test(s) ||
  s.split(/[-_]/).some(p => p.length >= 5 && /\d/.test(p) && /[a-z]/i.test(p))
const quote = v => `"${v.replace(/["\\]/g, '\\$&')}"`

function part(el) {
  const t = el.localName
  if (el.id && !hashed(el.id) && !/^(v-|:)/.test(el.id)) return '#' + CSS.escape(el.id)
  for (const a of ['data-testid', 'aria-label', 'name'])
    if (el.getAttribute(a)) return `${t}[${a}=${quote(el.getAttribute(a))}]`
  return t + [...el.classList].filter(c => !hashed(c) && !STATE.test(c)).slice(0, 2)
    .map(c => '.' + CSS.escape(c)).join('')
}

function nth(el, p) {
  const sibs = el.parentElement ? [...el.parentElement.children] : [el]
  if (p[0] === '#' || sibs.filter(e => e.matches(p)).length < 2) return p
  return `${p}:nth-of-type(${sibs.filter(e => e.localName === el.localName).indexOf(el) + 1})`
}

// Shortest descendant path of informative parts, else the full child path
export function selector(el) {
  const one = s => {const l = document.querySelectorAll(s); return l.length === 1 && l[0] === el}
  for (const sep of [' ', ' > ']) {
    let s = ''
    for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      const p = nth(e, part(e))
      if (sep !== ' ' || e === el || p !== e.localName) s = s ? p + sep + s : p
      if (one(s)) return s
    }
  }
  return ''
}

export function describe(el, region = null) {
  const {components, file} = probe(el), r = el.getBoundingClientRect()
  return {selector: selector(el), role: roleOf(el), name: nameOf(el), text: textOf(el),
    context: contextOf(el), components, file, rect: [r.x, r.y, r.width, r.height].map(Math.round), region}
}

// "button "Add machine" · EquipmentMachines"
export function label(el) {
  const n = nameOf(el), c = probe(el).components[0]
  return el.localName + (n ? ` "${clip(n, 40)}"` : '') + (c ? ' · ' + c : '')
}

const isRoot = el => {
  const c = probe(el).components
  return c.length > 0 && !same(c, el.parentElement && probe(el.parentElement).components)
}

// Covers (nearly) the window: the app's root, never what a note is about.  Not
// exact: zoom rounds the sizes.
export const whole = e => {
  const r = e.getBoundingClientRect(), d = document.documentElement
  return 0.9 * d.clientWidth <= r.width && 0.9 * d.clientHeight <= r.height
}

// Up from el to the nearest control, marked element or Vue component root, short
// of one that covers the window
export function snap(el) {
  for (let e = el; e && e !== document.body && !whole(e); e = e.parentElement)
    if (e.matches(MARKED) || isRoot(e)) return e
  return el
}

export const fits = (el, a) => roleOf(el) === a.role && nameOf(el) === a.name

// The selector, checked against role and name; else the best match on tag, role,
// name, text and components, nearest the old place; else null
export function find(a) {
  let el = null
  try {el = a.selector && document.querySelector(a.selector)} catch {}
  if (el && fits(el, a)) return el
  const tag = /(?:^|[\s>])([a-z][\w-]*)[^\s>]*$/.exec(a.selector || '')?.[1]
  if (!tag && !a.name && !a.text) return null
  let l = [...document.querySelectorAll(tag || '*')].filter(e => fits(e, a) &&
    (a.name || (a.text ? textOf(e) === a.text : same(probe(e).components, a.components))))
  if (l.length > 1) {
    const k = l.filter(e => same(probe(e).components, a.components))
    if (k.length) l = k
    const [x, y] = a.rect || [0, 0]
    const d = e => {const r = e.getBoundingClientRect(); return Math.hypot(r.x - x, r.y - y)}
    l.sort((p, q) => d(p) - d(q))
  }
  return l[0] || null
}
