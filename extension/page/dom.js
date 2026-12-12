// Element builder: h('button', {className, onclick}, ...children)
export function h(tag, props = {}, ...kids) {
  const el = Object.assign(document.createElement(tag), props)
  el.append(...kids.flat().filter(k => k != null && k !== false))
  return el
}

// <option>s from values or [value, label] pairs
export const opts = (list, v) => list.map(o => {
  const [value, label] = Array.isArray(o) ? o : [o, o]
  return h('option', {value, textContent: label, selected: value === v})
})

// A 16px line icon from path data
export const svg = d => `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
  stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`

export const PRIORITIES = ['high', 'normal', 'low']
export const rank = n => PRIORITIES.indexOf(n.priority)
export const NOTE = 'note'  // the label of every issue made here
// An open issue's work status (derived by the server); a closed one's state, closed: reason
export const STATUSES = [['todo', 'todo'], ['doing', 'in progress'], ['review', 'ready for review']]
export const STATES = ['open', ...['completed', 'not planned', 'duplicate'].map(r => ['closed:' + r, 'closed: ' + r])]
export const stateOf = n => n.state === 'closed' ? 'closed:' + n.resolution : n.state
export const urlOf = n => {try {return new URL(n.anchor.page.url)} catch {}}  // its page's
export const pathOf = n => urlOf(n)?.pathname || ''
export const statusText = n => n.state === 'closed' ? n.resolution : Object.fromEntries(STATUSES)[n.status] || n.state
