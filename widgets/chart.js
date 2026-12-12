// The SVG chart engine of the plan docs' progress charts (widgets.js) and the
// app's board: boxes in swimlanes or a grid, with arrows.  Styles: widgets.css.
const NS = 'http://www.w3.org/2000/svg'

export const svgEl = (tag, attrs, text) => {
  const e = document.createElementNS(NS, tag)
  for (const k in attrs) e.setAttribute(k, attrs[k])
  if (text !== undefined) e.textContent = text
  return e
}

// Split a label into lines that fit maxW, measured in the SVG's own units;
// in a box (inBox) the text takes the .lane-box font rules
function wrap(svg, text, maxW, attrs, inBox, maxLines) {
  const probe = svgEl('text', Object.assign({x: 0, y: -1000}, attrs))
  const holder = svgEl('g', {'aria-hidden': 'true', class: inBox ? 'lane-box' : ''})
  holder.append(probe); svg.append(holder)
  const fits = s => {probe.textContent = s; return probe.getComputedTextLength() <= maxW}
  const out = []
  let cur = ''
  const push = w => {
    // A single word that is too wide breaks between characters
    while (!fits(w) && 1 < w.length) {
      let n = w.length - 1
      while (1 < n && !fits(w.slice(0, n))) n--
      out.push(w.slice(0, n)); w = w.slice(n)
    }
    return w
  }
  String(text).split(/\s+/).filter(Boolean).forEach(w => {
    const next = cur ? cur + ' ' + w : w
    if (fits(next)) cur = next
    else {if (cur) out.push(cur); cur = push(w)}
  })
  if (cur) out.push(cur)
  if (maxLines && maxLines < out.length) {
    out.length = maxLines
    let last = out[maxLines - 1]
    while (last && !fits(last + '…')) last = last.slice(0, -1)
    out[maxLines - 1] = last + '…'
  }
  holder.remove()
  return out
}

// A text block of lines, vertically centered on cy
function textBlock(lines, x, cy, lh, attrs) {
  const t = svgEl('text', attrs)
  const top = cy - lines.length * lh / 2
  lines.forEach((s, i) => t.append(svgEl('tspan',
    {x, y: top + (i + 0.5) * lh, 'dominant-baseline': 'central'}, s)))
  return t
}

const W = 960
const BID = {class: 'bid'}, BNAME = {class: 'bname'}, LABEL_A = {class: 'lane-label'}
const BID_H = 14, BNAME_H = 11, LABEL_H = 14, BOX_PAD = 5
const PART = {class: 'bid', style: 'font-size: 10.5px'}, PART_H = 12.5

function box(i, layer, attrs) {
  const g = svgEl('g', Object.assign({class: 'lane-box' + (i.opt ? ' opt' : ''),
    'data-item': i.id, 'data-s': i.state || 'todo', 'data-l': layer || 'int',
    tabindex: 0, role: 'button'}, attrs))
  g.append(svgEl('title', {}, i.id + ' · ' + i.title + ' (' + (i.state || 'todo') + ')' +
    (i.note ? '\n' + i.note : '')))
  return g
}

// An id box: the id over its wrapped label
function idBox(svg, i, x, cy, w, lines, h, layer) {
  const g = box(i, layer)
  g.append(svgEl('rect', {x, y: cy - h / 2, width: w, height: h, rx: 5}))
  const top = cy - (BID_H + lines.length * BNAME_H) / 2, cx = x + w / 2
  g.append(svgEl('text', {x: cx, y: top + BID_H / 2, 'text-anchor': 'middle',
    'dominant-baseline': 'central', class: 'bid'}, i.id))
  g.append(textBlock(lines, cx, top + BID_H + lines.length * BNAME_H / 2, BNAME_H,
    {'text-anchor': 'middle', class: 'bname'}))
  return g
}

// An svg in a .pg-diagram in el, with the arrowhead of the chart id
export function newSvg(el, label, id = el.dataset.progressChart) {
  const svg = svgEl('svg', {viewBox: `0 0 ${W} 100`, role: 'img', 'aria-label': label})
  const defs = svgEl('defs')
  const m = svgEl('marker', {id: 'pg-ah-' + id, viewBox: '0 0 10 10',
    refX: 9, refY: 5, markerWidth: 6, markerHeight: 6, orient: 'auto'})
  m.append(svgEl('path', {class: 'ah', d: 'M0,0 L10,5 L0,10 z'}))
  defs.append(m); svg.append(defs)
  const wrapEl = document.createElement('div')
  wrapEl.className = 'pg-diagram'
  wrapEl.append(svg); el.append(wrapEl)
  return svg
}


// Swimlanes.  lanes: [[key, name, layer]]; items: lane, col, label, opt;
// an item with span: [firstLane, lastLane] is a tall box across those lanes
// that feeds the first item of each; edges: [[from, to]].  p.width: the
// chart's, else W; arrowheads: p.id's.
export function drawLanes(svg, p, lanes, place) {
  const CW = p.width || W, BX = k => 230 + 70 * k, BW = 64
  const laneIndex = {}
  lanes.forEach((l, i) => laneIndex[l[0]] = i)
  const layerOf = Object.fromEntries(lanes.map(l => [l[0], l[2]]))
  const bg = svgEl('g'), edges = svgEl('g'), boxes = svgEl('g')
  svg.append(bg, edges, boxes)

  // Box sizes first, so that each lane is as tall as its tallest box
  const size = {}, rows = lanes.map(() => 1), boxH = lanes.map(() => 34)
  const laneLines = lanes.map(([key, name]) =>
    wrap(svg, name && name !== key ? key + ' · ' + name : key, 132, LABEL_A))
  for (const i of place) {
    const w = i.w || BW
    const lines = wrap(svg, i.label || i.title, w - 2 * BOX_PAD, BNAME, true, 3)
    const h = Math.max(34, BID_H + lines.length * BNAME_H + 2 * BOX_PAD)
    size[i.id] = {lines, h, w}
    const k = laneIndex[i.lane]
    rows[k] = Math.max(rows[k], (i.row || 0) + 1)
    boxH[k] = Math.max(boxH[k], h)
  }
  const laneH = lanes.map((l, k) =>
    Math.max(52, rows[k] * (boxH[k] + 8) + 10, laneLines[k].length * LABEL_H + 18))
  const LT = [10]
  laneH.forEach((h, k) => LT.push(LT[k] + h))
  const mid = k => LT[k] + laneH[k] / 2
  svg.setAttribute('viewBox', `0 0 ${CW} ${LT[lanes.length] + 10}`)

  lanes.forEach((l, k) => {
    bg.append(svgEl('line', {x1: 20, x2: CW - 10, y1: LT[k], y2: LT[k], class: 'lifeline'}))
    bg.append(textBlock(laneLines[k], 20, mid(k), LABEL_H, LABEL_A))
  })

  const pos = {}
  for (const i of place) {
    const k = laneIndex[i.lane], {lines, h, w} = size[i.id]
    const rowH = (laneH[k] - 10) / rows[k]
    const cy = LT[k] + 5 + rowH * ((i.row || 0) + 0.5)
    const x = i.x ?? BX(i.col)
    pos[i.id] = {x, y: cy - h / 2, h, w, cy}
    boxes.append(idBox(svg, i, x, cy, w, lines, h, layerOf[i.lane]))
  }

  const arrow = (attrs, tag = 'line') => edges.append(svgEl(tag, Object.assign(attrs,
    {class: 'edge', 'marker-end': `url(#pg-ah-${p.id})`})))
  for (const i of p.items) {
    if (!i.span || i.col == null) continue
    const a = laneIndex[i.span[0]], b = laneIndex[i.span[1]]
    const top = LT[a] + 9, bot = LT[b + 1] - 9, x = BX(i.col), w = 56
    const g = box(i, null, {class: 'lane-box c0'})
    g.append(svgEl('rect', {x, y: top, width: w, height: bot - top, rx: 5}))
    g.append(svgEl('text', {x: x + w / 2, y: (top + bot) / 2 - 7, 'text-anchor': 'middle',
      'dominant-baseline': 'central', class: 'bid'}, i.id))
    g.append(svgEl('text', {x: x + w / 2, y: (top + bot) / 2 + 8, 'text-anchor': 'middle',
      'dominant-baseline': 'central', class: 'bname'}, i.label || ''))
    boxes.append(g)
    // Feeds the first item of each lane it spans
    for (let k = a; k <= b; k++) {
      const first = place.filter(j => laneIndex[j.lane] === k).sort((m, n) => m.col - n.col)[0]
      if (first) arrow({x1: x + w, x2: pos[first.id].x - 2, y1: mid(k), y2: mid(k)})
    }
  }
  for (const [a, b] of p.edges || []) {
    const s = pos[a], t = pos[b]
    if (!s || !t) continue
    // In a row: side to side, else over the boxes between; in other rows:
    // bottom to top, or top to bottom going up
    const up = t.cy < s.cy, sx = s.x + s.w / 2, tx = t.x + t.w / 2
    if (s.cy !== t.cy) arrow({x1: sx, y1: up ? s.y : s.y + s.h, x2: tx, y2: up ? t.y + t.h + 2 : t.y - 2})
    else if (s.x < t.x && !Object.values(pos).some(o => o.cy === s.cy && s.x < o.x && o.x < t.x))
      arrow({x1: s.x + s.w, y1: s.cy, x2: t.x - 2, y2: t.cy})
    else arrow({d: `M${sx},${s.y} C${sx},${s.y - 14} ${tx},${t.y - 14} ${tx},${t.y - 2}`}, 'path')
  }
}


// Lanes from the id prefixes; boxes flow left to right and wrap
export function drawFlow(svg, p) {
  const group = id => id.includes('.') ? id.slice(0, id.lastIndexOf('.')) :
    id.replace(/\d+$/, '')
  const lanes = [], place = [], BW = 104, GAP = 8, X0 = 160
  const perRow = Math.floor((W - 10 - X0 + GAP) / (BW + GAP))
  const n = {}
  for (const i of p.items) {
    const g = group(i.id)
    if (!(g in n)) {n[g] = 0; lanes.push([g, p.groups?.[g] ?? '', null])}
    const k = n[g]++
    place.push(Object.assign({}, i, {lane: g, row: Math.floor(k / perRow),
      x: X0 + (k % perRow) * (BW + GAP), w: BW}))
  }
  drawLanes(svg, {id: p.id, items: []}, lanes, place)
}


// A row for each item, a column for each track.  columns: [[key, name, layer]];
// an item's parts: {key: [label, state]}; an item without parts is one wide box.
export function drawGrid(svg, p) {
  let cols = p.columns
  if (!cols) {
    const keys = []
    for (const i of p.items) for (const k in i.parts || {}) keys.includes(k) || keys.push(k)
    cols = keys.map(k => [k, '', null])
  }
  const PX = k => 236 + 90 * k, PW = 84, X1 = PX(Math.max(cols.length, 1) - 1) + PW
  const bg = svgEl('g'), boxes = svgEl('g')
  svg.append(bg, boxes)
  cols.forEach(([key, name], k) => bg.append(textBlock(
    wrap(svg, name ? key + ' · ' + name : key, PW, LABEL_A), PX(k) + PW / 2, 18,
    LABEL_H, Object.assign({'text-anchor': 'middle'}, LABEL_A))))

  let y0 = 34
  for (const i of p.items) {
    const title = wrap(svg, i.id + ' · ' + (i.label || i.title), PX(0) - 32, LABEL_A, false, 3)
    const cells = []
    let rowH = Math.max(44, title.length * LABEL_H + 16)
    const parts = i.parts ? cols.map(([key, , layer], k) => i.parts[key] &&
      {x: PX(k), w: PW, part: i.parts[key], layer}) :
      [{x: PX(0), w: X1 - PX(0), part: [i.label || i.title, i.state], layer: null}]
    for (const c of parts) {
      if (!c) continue
      c.lines = wrap(svg, c.part[0], c.w - 8, PART, true, 3)
      c.h = Math.max(32, c.lines.length * PART_H + 12)
      rowH = Math.max(rowH, c.h + 12)
      cells.push(c)
    }
    const cy = y0 + rowH / 2
    bg.append(svgEl('line', {x1: 20, x2: W - 10, y1: y0, y2: y0, class: 'lifeline'}))
    bg.append(textBlock(title, 20, cy, LABEL_H, LABEL_A))
    for (const c of cells) {
      const g = box(Object.assign({}, i, {state: c.part[1]}), c.layer)
      g.append(svgEl('rect', {x: c.x, y: cy - c.h / 2, width: c.w, height: c.h, rx: 5}))
      g.append(textBlock(c.lines, c.x + c.w / 2, cy, PART_H,
        Object.assign({'text-anchor': 'middle'}, PART)))
      boxes.append(g)
    }
    y0 += rowH
  }
  svg.setAttribute('viewBox', `0 0 ${W} ${y0 + 6}`)
}

