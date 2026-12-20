// The issue dialog: title, description (plain text), its project, from projects (parents
// first), a label and priority; for an existing one its state (closed: reason),
// its last events and a comment box.  nav: [i, of], the issue's place among overlapping
// ones, with prev/next chevrons that save and switch.  Resolves {fields, comment, step}
// with the changed fields only and the switch (-1, 1), or null (Esc, Cancel).
import {h, svg, opts, NOTE, PRIORITIES, STATES, stateOf} from './dom.js'

const PREV = svg('<path d="m15 18-6-6 6-6"/>'), NEXT = svg('<path d="m9 18 6-6-6-6"/>')

const SHOWN = 5  // events
const said = {comment: d => d.text, state: d => `set ${d.new}` + (d.resolution ? ` (${d.resolution})` : ''),
  work: () => 'is working on it', review: () => 'marked it ready for review',
  question: d => 'asks: ' + d.questions.map(q => q.question).join(' '), image: () => 'added an image'}

export function dialog(ui, n, {labels, crumb, rect, isNew, nav, projects = [], project}) {
  return new Promise(resolve => {
    const title = h('input', {className: 'title', value: n.title, placeholder: 'Title: what should change?'})
    const text = h('textarea', {value: n.body || '', rows: 3, placeholder: 'Description'})
    const select = (k, list) => h('select', {title: k}, opts(list, n[k]))
    // The select sets the first label but note
    const first = n.labels?.find(l => l !== NOTE) || '', rest = n.labels?.filter(l => l !== first) || []
    const label = h('select', {title: 'label'},
      opts([['', 'No label'], ...!first || labels.includes(first) ? labels : [...labels, first]], first))
    const priority = select('priority', PRIORITIES)
    const state = !isNew && h('select', {title: 'state'}, opts(STATES, stateOf(n)))
    const comment = !isNew && h('textarea', {rows: 2, placeholder: 'Comment'})
    const depth = {}, tree = projects.map(p =>
      [p.key, '\u00a0\u00a0\u00a0'.repeat(depth[p.key] = p.parent ? depth[p.parent] + 1 : 0) + p.title])
    // An issue in a project not listed (another repo's) keeps it: no select
    const proj = (isNew ? tree.length : tree.some(([k]) => k === project)) &&
      h('select', {title: 'project', className: 'project'}, opts(tree, project))
    const done = v => {form.remove(); resolve(v)}
    const save = (more = {}, step) => {
      if (!title.value.trim()) return title.focus()
      const [s, resolution = null] = state ? state.value.split(':') : []
      const v = {title: title.value.trim(), body: text.value.trim(),
        labels: [...new Set([label.value, ...rest].filter(Boolean))],
        priority: priority.value, ...s && {state: s, resolution}, ...proj && {project: proj.value}, ...more}
      const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
      done({fields: Object.fromEntries(Object.entries(v).filter(([k, x]) => !same(x, n[k]))),
        comment: comment && comment.value.trim(), step})
    }
    const button = (textContent, onclick, className = '') => h('button', {type: 'button', textContent, onclick, className})
    const chevron = (innerHTML, step) => h('button', {type: 'button', className: 'icon', innerHTML,
      title: 'Save and show the ' + (step < 0 ? 'previous' : 'next'), onclick: () => save({}, step)})
    const answered = new Set((n.events || []).filter(e => e.kind === 'answer').map(e => e.data.question))
    // Old state events to doing or done: their work or review event says it
    const events = (n.events || []).filter(e => said[e.kind] && !(e.kind === 'state' && ['doing', 'done'].includes(e.data.new)))
      .slice(-SHOWN)
    const form = h('form', {className: 'dialog',
      onsubmit: e => {e.preventDefault(); save()},
      onkeydown: e => {
        if (e.key === 'Escape') done(null)
        else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) save()
      }},
      h('div', {className: 'row'},
        h('div', {className: 'crumb grow', textContent: [n.ref, crumb].filter(Boolean).join(' · '), title: crumb}),
        nav && [chevron(PREV, -1), h('span', {className: 'crumb', textContent: nav.join(' of ')}), chevron(NEXT, 1)]),
      title,
      text,
      proj,
      h('div', {className: 'row'}, label, priority, state),
      events.length > 0 && h('div', {className: 'thread'}, events.map(e => h('div', {className: 'event'},
        h('b', {textContent: e.author + (e.kind === 'comment' ? ': ' : ' ')}), said[e.kind](e.data),
        e.kind === 'question' && !answered.has(e.id) && h('small', {textContent: ' Answer it in jmpdsk.'})))),
      comment,
      h('div', {className: 'row'},
        h('span', {className: 'grow'}),
        n.state === 'closed' && button('Reopen', () => save({state: 'open', resolution: null})),
        button('Cancel', () => done(null)),
        h('button', {className: 'primary', textContent: 'Save'})))
    ui.append(form)

    // Below the element, else above, else inside the viewport
    const H = form.offsetHeight, W = form.offsetWidth
    const y = rect.bottom + 8 + H <= innerHeight ? rect.bottom + 8 : rect.top - 8 - H
    form.style.top = Math.max(8, Math.min(innerHeight - H - 8, y)) + 'px'
    form.style.left = Math.max(8, Math.min(innerWidth - W - 8, rect.left)) + 'px'
    title.focus()
  })
}
