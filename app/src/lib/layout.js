// The whole layout, remembered in this browser: left panel, tree expansion,
// tab groups with their tabs, locks and sizes.  A tab shows one item: an
// agent or session id, "timers:<session id>" or "doc:<url>"; null when empty.
// A tab's home is the group it was opened in or last dragged to.
import {reactive, watch} from 'vue'

const KEY = 'jmpdsk-layout'
const group = () => ({tabs: [], sel: null, size: 1})
const fresh = () => ({left: 288, open: {agents: true, docs: true}, hideDone: false,
  groups: [group()], active: 0, next: 1})

function load() {
  // Layouts saved under the old name (jmpdesk) carry over
  try {return {...fresh(), ...JSON.parse(localStorage.getItem(KEY) ?? localStorage.getItem('jmpdesk-layout'))}}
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
  const t = {id: layout.next++, item, locked: false, home: gi}
  layout.groups[gi].tabs.push(t)
  select(gi, layout.groups[gi].tabs.at(-1))
}

export function closeTab(gi, t) {
  const g = layout.groups[gi], i = g.tabs.indexOf(t)
  g.tabs.splice(i, 1)
  if (g.sel === t.id) g.sel = g.tabs[Math.min(i, g.tabs.length - 1)]?.id ?? null
}

// Move a tab to group toGi, before tab beforeId (else at the end)
export function moveTab(fromGi, id, toGi, beforeId = null) {
  const from = layout.groups[fromGi], t = from.tabs.find(t => t.id === id)
  if (!t || id === beforeId) return
  closeTab(fromGi, t)
  t.home = toGi
  const to = layout.groups[toGi], i = to.tabs.findIndex(t => t.id === beforeId)
  to.tabs.splice(i < 0 ? to.tabs.length : i, 0, t)
  select(toGi, t)
}

// Focus the tab showing item, else load it into group gi's tab (the active
// group; -1: the rightmost); when that one is locked, into the group's next
// unlocked tab, else a new tab
export function openItem(item, gi = layout.active) {
  for (const [gi, g] of layout.groups.entries()) {
    const t = g.tabs.find(t => t.item === item)
    if (t) return select(gi, t)
  }
  gi = gi < 0 ? layout.groups.length - 1 : Math.min(gi, layout.groups.length - 1)
  const g = layout.groups[gi]
  const i = Math.max(g.tabs.indexOf(selTab(g)), 0)
  const t = [...g.tabs.slice(i), ...g.tabs.slice(0, i)].find(t => !t.locked)
  if (!t) return addTab(gi, item)
  t.item = item
  select(gi, t)
}

// 1, 2 or 3 groups.  Tabs of removed groups move to the last one kept, and
// go back home, with the selection they had, when their group returns.
export function setGroups(n) {
  const gs = layout.groups
  gs.forEach((g, gi) => g.tabs.forEach(t => t.home ??= gi))
  while (gs.length < n) {
    const gi = gs.length, g = group()
    for (const [fi, f] of gs.entries())
      for (const t of f.tabs.filter(t => t.home === gi)) {closeTab(fi, t); g.tabs.push(t)}
    g.sel = g.tabs.find(t => t.id === layout.sels?.[gi])?.id ?? g.tabs[0]?.id ?? null
    gs.push(g)
  }
  layout.sels = {...layout.sels}
  for (const [i, g] of gs.splice(n).entries()) {
    layout.sels[n + i] = g.sel
    gs[n - 1].tabs.push(...g.tabs)
  }
  gs.forEach(g => g.size = 1)
  if (!selTab(gs[n - 1])) gs[n - 1].sel = gs[n - 1].tabs[0]?.id ?? null
  layout.active = Math.min(layout.active, n - 1)
}

export const toggle = key => layout.open[key] = !layout.open[key]

// Show an item alone in a new browser tab
export const popOut = item => window.open('/#view=' + encodeURIComponent(item), '_blank')
