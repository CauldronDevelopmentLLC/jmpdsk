// Shared widgets for the plan docs.  All status comes from progress.json.
//   <div data-progress-chart="app"></div>  bar and chart, near the top of a doc
//   <div data-progress="app"></div>        item table with notes and dates (agent detail)
//   <div data-progress-all></div>          one row per project (the plan's front page)
//   <div data-decisions="/myproject/docs/design.html"></div>  the doc's
//                                          decisions: open, then settled
//   <div data-decisions-all></div>         open decisions of every doc
//   <nav data-toc></nav>                   contents, first in <body>
// The chart picks its form from the project's data:
//   columns or parts  a grid: one row per item, one column per track
//   lanes             swimlanes: items placed by lane and col, with edges
//   otherwise         lanes by id prefix ("P1.3" -> "P1"), boxes in order
// Clicking a box scrolls to the element with data-item="<id>", if any.
// Doc paths in progress.json ("doc", decision keys) are absolute URL paths.
// Project ids are per repo: an id names the project in this doc's repo (the
// URL's first folder), else the only project with that id.
// Page scripts that need the data: const data = await window.PROGRESS
(() => {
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


  // The chart engine: chart.js beside this script, once loaded
  let C

  function chart(el, p) {
    if (!p) return el.textContent = 'Not in progress.json: ' + el.dataset.progressChart
    const c = count(p)
    el.innerHTML = `<div class="pg-head"><b class="pg-title">${esc(p.title)}</b>` +
      `${pill(c.state)}${bar(c)}</div>`
    if (!p.items?.length) return
    const svg = C.newSvg(el, p.title + ' progress')
    if (p.columns || p.items.some(i => i.parts)) C.drawGrid(svg, p)
    else if (p.lanes) C.drawLanes(svg, p, p.lanes,
      p.items.filter(i => i.lane && i.col != null && !i.span))
    else C.drawFlow(svg, p)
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


  // The page is at /_p/<n>-<key>/<path>; the first n parts of path are its
  // scope, whose ?progress is its repo's progress.json
  const [, key, n, page] = location.pathname.match(/^(\/_p\/(\d+)-\w+)(\/.*)/)
  const scope = key + page.split('/').slice(0, +n + 1).join('/') + '/'

  // An item with parts stores state only on its parts; its own state is computed
  const partsState = i => {
    if ('state' in i) console.error('progress.json: ' + i.id + ' has both state and parts')
    const s = Object.values(i.parts).map(p => p[1])
    return s.every(x => x === 'done') ? 'done' :
      s.some(x => x === 'done' || x === 'doing') ? 'doing' : 'todo'
  }

  window.PROGRESS = fetch(scope + '?progress').then(r => r.json()).then(data => {
    for (const p of data.projects)
      for (const i of p.items || []) if (i.parts) i.state = partsState(i)
    return data
  })

  Promise.all([window.PROGRESS, import(location.origin + '/_/chart.js')]).then(([data, c]) => {
    C = c
    const repo = page.split('/')[1]
    const byId = id => {
      const ps = data.projects.filter(p => p.id === id)
      return ps.find(p => p.repo === repo) || (ps.length === 1 ? ps[0] : undefined)
    }
    const draw = () => {
      document.querySelectorAll('[data-progress]').forEach(el =>
        table(el, byId(el.dataset.progress)))
      document.querySelectorAll('[data-progress-chart]').forEach(el =>
        chart(el, byId(el.dataset.progressChart)))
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
