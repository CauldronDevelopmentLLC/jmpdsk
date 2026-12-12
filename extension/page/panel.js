// Corner panel.  Collapsed: open issues on this page, the pins toggle and the
// pick button.  Expanded: the page's issues with filters, and the settings.
import {h, svg, opts, pathOf, rank, PRIORITIES, STATUSES, statusText} from './dom.js'

const EYE = svg('<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>')
const PICK = svg('<circle cx="12" cy="12" r="8"/><path d="M12 2v5M12 17v5M2 12h5M17 12h5"/>')
const PEN = svg('<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>')
const CORNERS = [['br', 'Bottom right'], ['bl', 'Bottom left'], ['tr', 'Top right'], ['tl', 'Top left']]

// A: {S, here(n), found(n), pick(), go(n), edit(n), set(k, v), refresh()}
export function panel(ui, A) {
  const box = h('div'), f = {label: '', priority: '', status: ''}
  let open = false
  ui.append(box)

  const filter = (k, list) => h('select', {title: k, onchange: e => {f[k] = e.target.value; render()}},
    opts(list, f[k]))

  function row(n) {
    const here = A.here(n), lost = here && !A.found(n)
    return h('div', {className: here ? 'item' : 'item away'},
      h('button', {className: 'note', onclick: () => A.go(n)},
        h('i', {className: `dot ${n.priority} ${n.status}`}),
        h('span', {className: 'text', textContent: n.title}),
        h('span', {className: 'meta', textContent:
          [n.ref, n.labels.join(', '), statusText(n), lost && 'not found'].filter(Boolean).join(' · ')})),
      h('button', {className: 'icon', title: 'Edit', innerHTML: PEN, onclick: () => A.edit(n)}))
  }

  function render() {
    const {S} = A
    box.className = 'panel ' + S.corner
    const all = S.issues.filter(n => n.status !== 'review'), count = all.filter(A.here).length + '/' + all.length
    const bar = h('div', {className: 'bar'},
      S.error && h('span', {className: 'error', textContent: S.error, title: S.error}),
      h('button', {className: 'count', title: open ? 'Close' : 'Issues: this page / this site',
        textContent: count, onclick: () => {open = !open; render(); if (open) A.refresh()}}),
      h('button', {className: S.pins ? 'on' : '', title: 'Show pins', innerHTML: EYE,
        onclick: () => A.set('pins', !S.pins)}),
      h('button', {title: 'Add an issue (Alt+Shift+M)', innerHTML: PICK, onclick: A.pick}))
    if (!open) return box.replaceChildren(bar)

    const list = S.issues.filter(n => (!f.label || n.labels.includes(f.label)) &&
      (!f.priority || n.priority === f.priority) && (!f.status || n.status === f.status))
      .sort((a, b) => A.here(b) - A.here(a) || pathOf(a).localeCompare(pathOf(b)) || rank(a) - rank(b) ||
        (b.created || '').localeCompare(a.created || ''))
    // By page, this one first, each under its path
    const rows = list.flatMap((n, i) => [pathOf(n) !== pathOf(list[i - 1] || {}) &&
      h('div', {className: 'path', textContent: pathOf(n) + (A.here(n) ? ' (this page)' : '')}), row(n)]).filter(Boolean)
    box.replaceChildren(h('div', {className: 'body'},
      h('div', {className: 'row'},
        filter('label', [['', 'Any label'], ...S.labels]),
        filter('priority', [['', 'Any priority'], ...PRIORITIES]),
        filter('status', [['', 'Any status'], ...STATUSES])),
      h('div', {className: 'list'}, rows.length ? rows :
        h('div', {className: 'empty', textContent: 'No issues'})),
      h('div', {className: 'row settings'},
        h('label', {}, h('input', {type: 'checkbox', checked: S.pins,
          onchange: e => A.set('pins', e.target.checked)}), ' Pins'),
        h('select', {title: 'Corner', onchange: e => A.set('corner', e.target.value)}, opts(CORNERS, S.corner)))),
      bar)
  }

  return {render, get open() {return open}}
}
