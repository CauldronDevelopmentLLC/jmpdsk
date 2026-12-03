// The whole layout, remembered in this browser: left panel, tree expansion,
// tab groups with their tabs, locks and sizes.  A tab shows one item: an
// agent or session id, "timers:<session id>" or "doc:<url>"; null when empty.
import {reactive, watch} from 'vue'

const KEY = 'jmpdesk-layout'
const group = () => ({tabs: [], sel: null, size: 1})
const fresh = () => ({left: 288, open: {agents: true, docs: true}, hideDone: false,
  groups: [group()], active: 0, next: 1})

function load() {
  try {return {...fresh(), ...JSON.parse(localStorage.getItem(KEY))}}
  catch {return fresh()}
}

export const layout = reactive(load())
watch(layout, () => localStorage.setItem(KEY, JSON.stringify(layout)), {deep: true})

export const selTab = g => g.tabs.find(t => t.id === g.sel)

export function select(gi, t) {
  layout.active = gi
  layout.groups[gi].sel = t.id
}

export function addTab(gi, item = null) {
  const t = {id: layout.next++, item, locked: false}
  layout.groups[gi].tabs.push(t)
  select(gi, layout.groups[gi].tabs.at(-1))
}

export function closeTab(gi, t) {
  const g = layout.groups[gi], i = g.tabs.indexOf(t)
  g.tabs.splice(i, 1)
  if (g.sel === t.id) g.sel = g.tabs[Math.min(i, g.tabs.length - 1)]?.id ?? null
}

// Focus the tab showing item, else load it into the active group's tab,
// or into a new tab when that one is locked
export function openItem(item) {
  for (const [gi, g] of layout.groups.entries()) {
    const t = g.tabs.find(t => t.item === item)
    if (t) return select(gi, t)
  }
  const gi = Math.min(layout.active, layout.groups.length - 1), t = selTab(layout.groups[gi])
  if (!t || t.locked) return addTab(gi, item)
  t.item = item
  select(gi, t)
}

// 1, 2 or 3 groups; tabs of removed groups move to the last one kept
export function setGroups(n) {
  const gs = layout.groups
  while (gs.length < n) gs.push(group())
  for (const g of gs.splice(n)) gs[n - 1].tabs.push(...g.tabs)
  gs.forEach(g => g.size = 1)
  if (!selTab(gs[n - 1])) gs[n - 1].sel = gs[n - 1].tabs[0]?.id ?? null
  layout.active = Math.min(layout.active, n - 1)
}

export const toggle = key => layout.open[key] = !layout.open[key]
