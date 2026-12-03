// Shared widgets for the plan docs.  All status comes from progress.json.
//   <div data-progress-chart="cam"></div>  bar and chart, near the top of a doc
//   <div data-progress="cam"></div>        item table with notes and dates (agent detail)
//   <div data-progress-all></div>          one row per project (the plan's front page)
//   <div data-decisions="/camotics-online/docs/cam-design.html"></div>  the doc's
//                                          decisions: open, then settled
//   <div data-decisions-all></div>         open decisions of every doc
//   <nav data-toc></nav>                   contents, first in <body>
// The chart picks its form from the project's data:
//   columns or parts  a grid: one row per item, one column per track
//   lanes             swimlanes: items placed by lane and col, with edges
//   otherwise         lanes by id prefix ("P1.3" -> "P1"), boxes in order
// Clicking a box scrolls to the element with data-item="<id>", if any.
// Doc paths in progress.json ("doc", decision keys) are absolute URL paths.
// Page scripts that need the data: const data = await window.PROGRESS
(() => {
  const NS = 'http://www.w3.org/2000/svg'
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c])

  const count = p => {
    const items = (p.items || []).filter(i => i.state !== 'dropped')
    const done = items.filter(i => i.state === 'done').length
    const doing = items.filter(i => i.state === 'doing').map(i => i.id)
    const state = p.state || (!items.length ? 'idea' : done === items.length ?
      'done' : done || doing.length ? 'building' : 'todo')
    return {done, total: items.length, doing, state}
  }

  const bar = c => c.total ?
    `<span class="pg-barw" title="${c.done} of ${c.total}"><span class="pg-bar">` +
    `<i style="width:${100 * c.done / c.total}%"></i></span>` +
    `<b>${c.done}/${c.total}</b></span>` : '<span></span>'

  const pill = s => `<span class="pg-pill" data-s="${esc(s)}">${esc(s)}</span>`


  // SVG helpers
  const svgEl = (tag, attrs, text) => {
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

  function newSvg(el, label) {
    const svg = svgEl('svg', {viewBox: `0 0 ${W} 100`, role: 'img', 'aria-label': label})
    const defs = svgEl('defs')
    const m = svgEl('marker', {id: 'pg-ah-' + el.dataset.progressChart, viewBox: '0 0 10 10',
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
  // that feeds the first item of each; edges: [[from, to]].
  function drawLanes(svg, p, lanes, place) {
    const BX = k => 230 + 70 * k, BW = 64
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
    svg.setAttribute('viewBox', `0 0 ${W} ${LT[lanes.length] + 10}`)

    lanes.forEach((l, k) => {
      bg.append(svgEl('line', {x1: 20, x2: W - 10, y1: LT[k], y2: LT[k], class: 'lifeline'}))
      bg.append(textBlock(laneLines[k], 20, mid(k), LABEL_H, LABEL_A))
    })

    const pos = {}
    for (const i of place) {
      const k = laneIndex[i.lane], {lines, h, w} = size[i.id]
      const rowH = (laneH[k] - 10) / rows[k]
      const cy = LT[k] + 5 + rowH * ((i.row || 0) + 0.5)
      const x = i.x ?? BX(i.col)
      pos[i.id] = {x, y: cy - h / 2, h, w, k}
      boxes.append(idBox(svg, i, x, cy, w, lines, h, layerOf[i.lane]))
    }

    const arrow = attrs => edges.append(svgEl('line', Object.assign(attrs,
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
      arrow(s.k === t.k ?
        {x1: s.x + s.w, y1: mid(s.k), x2: t.x - 2, y2: mid(t.k)} :
        {x1: s.x + s.w / 2, y1: s.y + s.h, x2: t.x + t.w / 2, y2: t.y - 2})
    }
  }


  // Lanes from the id prefixes; boxes flow left to right and wrap
  function drawFlow(svg, p) {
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
  function drawGrid(svg, p) {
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


  function chart(el, p) {
    if (!p) return el.textContent = 'Not in progress.json: ' + el.dataset.progressChart
    const c = count(p)
    el.innerHTML = `<div class="pg-head"><b class="pg-title">${esc(p.title)}</b>` +
      `${pill(c.state)}${bar(c)}</div>`
    if (!p.items?.length) return
    const svg = newSvg(el, p.title + ' progress')
    if (p.columns || p.items.some(i => i.parts)) drawGrid(svg, p)
    else if (p.lanes) drawLanes(svg, p, p.lanes,
      p.items.filter(i => i.lane && i.col != null && !i.span))
    else drawFlow(svg, p)
  }

  function table(el, p) {
    if (!p) return el.textContent = 'Not in progress.json: ' + el.dataset.progress
    if (!p.items?.length) return el.innerHTML = ''
    let html = '<table class="pg-items"><tbody>'
    for (const i of p.items)
      html += `<tr data-s="${esc(i.state)}"><td>${esc(i.id)}</td>` +
        `<td>${esc(i.title)}${i.note ? `<div class="pg-note">${esc(i.note)}</div>` : ''}</td>` +
        `<td>${pill(i.state)}</td><td>${esc(i.date)}</td></tr>`
    el.innerHTML = html + '</tbody></table>'
  }

  function all(el, data) {
    let html = '<span class="hd">Plan or doc</span><span class="hd">State</span>' +
      '<span class="hd">Progress</span><span class="hd">Next</span>'
    for (const p of data.projects) {
      const c = count(p)
      const next = p.next || (c.doing.length ? 'In progress: ' + c.doing.join(', ') : '')
      html += `<a href="${esc(p.doc)}">${esc(p.title)}</a>${pill(c.state)}` +
        `${bar(c)}<span class="pg-next">${esc(next)}</span>`
    }
    el.classList.add('pg-all')
    el.innerHTML = html
  }


  // Decisions: progress.json "decisions": {"<doc path>": [{id, q, state: open|settled,
  // text, options: [...], recommend, when, choice, rejected, date, layers}]}
  const md = s => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>')

  const openDecision = (d, doc) =>
    `<div class="dc-open" data-item="${esc(d.id)}"${d.layers ? ` data-layer="${esc(d.layers)}"` : ''}>` +
    `<div class="dc-q"><b>${md(d.q)}</b>${d.when ? `<span class="dc-when">${esc(d.when)}</span>` : ''}` +
    (doc ? `<a class="dc-doc" href="${esc(doc)}">${esc(doc.replace(/^.*\/|\.html$/g, ''))}</a>` : '') + '</div>' +
    (d.text ? `<p>${md(d.text)}</p>` : '') +
    (d.options ? '<ul>' + d.options.map(o => `<li>${md(o)}</li>`).join('') + '</ul>' : '') +
    (d.recommend ? `<p class="dc-rec"><b>Recommend:</b> ${md(d.recommend)}</p>` : '') + '</div>'

  function decisions(el, list) {
    if (!list) return el.textContent = 'No decisions in progress.json for ' + el.dataset.decisions
    const open = list.filter(d => d.state === 'open'), settled = list.filter(d => d.state !== 'open')
    // data-only="settled" when open decisions show elsewhere (data-decisions-all)
    let html = el.dataset.only === 'settled' ? '' : `<h3 class="dc-h">Open (${open.length})</h3>` +
      (open.map(d => openDecision(d)).join('') || '<p class="dc-none">None.</p>')
    if (settled.length) {
      html += '<h3 class="dc-h">Settled</h3><div class="dc-scroll"><table class="dc-table"><thead><tr>' +
        '<th>Decision</th><th>Choice</th><th>Rejected, and why</th></tr></thead><tbody>'
      for (const d of settled)
        html += `<tr data-item="${esc(d.id)}"${d.layers ? ` data-layer="${esc(d.layers)}"` : ''}>` +
          `<td>${md(d.q)}${d.date ? `<div class="dc-date">${esc(d.date)}</div>` : ''}</td>` +
          `<td>${md(d.choice)}</td><td>${md(d.rejected || '—')}</td></tr>`
      html += '</tbody></table></div>'
    }
    el.innerHTML = html
  }

  function decisionsAll(el, data) {
    let html = ''
    for (const [doc, list] of Object.entries(data.decisions || {}))
      for (const d of list) if (d.state === 'open') html += openDecision(d, doc)
    el.innerHTML = html || '<p class="dc-none">No open decisions.</p>'
  }


  // Click or Enter on a box goes to the element that describes the item
  const go = g => {
    const t = document.querySelector(`[data-item="${CSS.escape(g.dataset.item)}"]:not(.lane-box)`)
    if (!t) return
    t.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ?
      'auto' : 'smooth', block: 'center'})
    t.classList.add('flash')
    setTimeout(() => t.classList.remove('flash'), 1400)
  }
  addEventListener('click', e => {const g = e.target.closest?.('.lane-box'); if (g) go(g)})
  addEventListener('keydown', e => {
    const g = e.target.closest?.('.lane-box')
    if (g && (e.key === 'Enter' || e.key === ' ')) {e.preventDefault(); go(g)}
  })

  const ready = f => document.readyState === 'loading' ?
    addEventListener('DOMContentLoaded', f) : f()


  // Contents: the page's h2 headings, each with its h3s in a group that opens
  // while the reader is in it.  The nav's own children (e.g. filters) stay
  // above the list.  Headings in [data-toc-skip] are left out.  A hamburger at
  // the top left toggles it.  When WIDE it docks beside the page, else it
  // overlays the page and a link, Escape or a click outside closes it.  The
  // reader's choice is kept per browser, apart for wide and narrow.
  const WIDE = matchMedia('(min-width: 1100px)')  // as in widgets.css
  const store = (k, v) => {  // localStorage, if the frame allows it
    try {return v === undefined ? localStorage.getItem(k) : localStorage.setItem(k, v)} catch {}
  }

  function toc(nav) {
    const root = document.documentElement, btn = document.createElement('button')
    btn.type = 'button'; btn.className = 'toc-btn'; btn.innerHTML = '<i></i><i></i><i></i>'
    nav.id ||= 'toc'
    btn.setAttribute('aria-controls', nav.id)
    btn.setAttribute('aria-label', 'Contents'); nav.setAttribute('aria-label', 'Contents')
    nav.before(btn)

    const key = () => 'toc:' + (WIDE.matches ? 'wide' : 'narrow')
    const isOpen = () => root.classList.contains('toc-open')
    const set = (open, user) => {
      root.classList.toggle('toc-open', open)
      btn.setAttribute('aria-expanded', open)
      if (user) {nav.classList.add('toc-anim'); store(key(), open ? 'open' : 'closed')}
    }
    const init = () => {const s = store(key()); set(s ? s === 'open' : WIDE.matches)}
    init()
    WIDE.addEventListener('change', init)
    btn.addEventListener('click', () => set(!isOpen(), true))
    const close = () => {if (!WIDE.matches && isOpen()) set(false, true)}
    nav.addEventListener('click', e => e.target.closest('a') && close())
    addEventListener('click', e => nav.contains(e.target) || btn.contains(e.target) || close())
    addEventListener('keydown', e => {
      if (e.key === 'Escape' && !WIDE.matches && isOpen()) {close(); btn.focus()}
    })

    ready(() => {
      const list = document.createElement('ul')
      list.className = 'toc-list'
      nav.append(list)
      const ids = new Set([...document.querySelectorAll('[id]')].map(e => e.id))
      const idOf = (el, text) => {
        if (el.id) return el.id
        const base = text.toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, '-')
          .replace(/^-|-$/g, '') || 'section'
        let id = base, n = 2
        while (ids.has(id)) id = base + '-' + n++
        ids.add(id)
        return el.id = id
      }

      // targets: [element, link, its h2's li] in document order
      const targets = [], groups = []
      let group
      for (const h of document.querySelectorAll('h2, h3')) {
        const h2 = h.tagName === 'H2'
        if (nav.contains(h) || h.closest('[data-toc-skip], .dc-h') || !(h2 || group)) continue
        const text = h.textContent.trim(), li = document.createElement('li')
        const a = document.createElement('a')
        // An h2 links to its section, if the section has an id
        const sec = h2 && !h.id ? h.closest('section[id]') : null
        const t = sec?.querySelector('h2') === h ? sec : h
        a.href = '#' + idOf(t, text); a.textContent = text
        if (h2) {
          group = li; groups.push(li)
          li.innerHTML = '<div class="row"></div><ul></ul>'
          li.firstChild.append(a)
          list.append(li)
        } else {li.append(a); group.lastChild.append(li)}
        targets.push([t, a, group])
      }

      const show = (li, on) => {
        if (li.tog) {li.lastChild.hidden = !on; li.tog.setAttribute('aria-expanded', on)}
      }
      for (const li of groups) {
        const ul = li.lastChild
        if (!ul.children.length) {ul.remove(); continue}
        const b = li.tog = document.createElement('button')
        b.type = 'button'; b.className = 'tog'
        b.setAttribute('aria-label', 'Show or hide the parts of ' + li.firstChild.textContent)
        b.addEventListener('click', () => {li.pinned = ul.hidden; show(li, li.pinned)})
        li.firstChild.append(b)
        show(li, false)
      }

      let cur
      const update = () => {
        const line = Math.min(innerHeight * .3, 200)
        let t = targets[0]
        for (const x of targets) if (x[0].getBoundingClientRect().top - 4 <= line) t = x; else break
        if (!t || t === cur) return
        cur = t
        list.querySelectorAll('.cur, .cur-in').forEach(a => a.classList.remove('cur', 'cur-in'))
        list.querySelector('[aria-current]')?.removeAttribute('aria-current')
        const [, a, g] = t, ga = g.querySelector('a')
        a.classList.add('cur'); a.setAttribute('aria-current', 'location')
        if (ga !== a) ga.classList.add('cur-in')
        // Open the current group; close the others the reader did not open
        groups.forEach(li => show(li, li === g || li.pinned))
        // Keep the current link in view, without scrolling the page
        const nr = nav.getBoundingClientRect(), ar = a.getBoundingClientRect()
        if (ar.top < nr.top + 60 || nr.bottom - 20 < ar.bottom)
          nav.scrollTop += ar.top - nr.top - nr.height / 3
      }
      let queued
      const later = () => queued ||= requestAnimationFrame(() => {queued = 0; update()})
      addEventListener('scroll', later, {passive: true})
      addEventListener('resize', later)
      update()
    })
  }

  // Set up as soon as the nav exists, so the page does not shift later
  const findToc = () => {const n = document.querySelector('[data-toc]'); if (n) toc(n); return n}
  findToc() || ready(findToc)


  // progress.json is next to this script
  const src = document.currentScript.getAttribute('src')
  const root = src.slice(0, src.lastIndexOf('/') + 1)

  // An item with parts stores state only on its parts; its own state is computed
  const partsState = i => {
    if ('state' in i) console.error('progress.json: ' + i.id + ' has both state and parts')
    const s = Object.values(i.parts).map(p => p[1])
    return s.every(x => x === 'done') ? 'done' :
      s.some(x => x === 'done' || x === 'doing') ? 'doing' : 'todo'
  }

  window.PROGRESS = fetch(root + 'progress.json').then(r => r.json()).then(data => {
    for (const p of data.projects)
      for (const i of p.items || []) if (i.parts) i.state = partsState(i)
    return data
  })

  window.PROGRESS.then(data => {
    const byId = Object.fromEntries(data.projects.map(p => [p.id, p]))
    const draw = () => {
      document.querySelectorAll('[data-progress]').forEach(el =>
        table(el, byId[el.dataset.progress]))
      document.querySelectorAll('[data-progress-chart]').forEach(el =>
        chart(el, byId[el.dataset.progressChart]))
      document.querySelectorAll('[data-progress-all]').forEach(el => all(el, data))
      document.querySelectorAll('[data-decisions]').forEach(el =>
        decisions(el, data.decisions?.[el.dataset.decisions]))
      document.querySelectorAll('[data-decisions-all]').forEach(el => decisionsAll(el, data))
    }
    ready(draw)
    // The labels are measured, so measure again when the web fonts arrive
    document.fonts?.ready.then(draw)
  })
})()
