// The whole layout, remembered in this browser: left panel, tree expansion,
// tab groups with their tabs, locks and sizes.  A tab shows one item: an
// agent or session id, "timers:<session id>", "dir:<repo>/<path>" or
// "file:<repo>/<path>" (any #L10-L20 lines are a place in the same item);
// null when empty.
// A tab's home is the group it was opened in or last dragged to.
import {reactive, watch} from 'vue'

const KEY = 'jmpdsk-layout'
const group = () => ({tabs: [], sel: null, size: 1})
const fresh = () => ({left: 288, open: {agents: true, docs: true}, hideDone: true,
  groups: [group()], active: 0, next: 1})

function load() {
  // Layouts saved under the old name (jmpdesk) carry over; their "doc:/<repo>/<path>" items are files
  try {
    const l = {...fresh(), ...JSON.parse(localStorage.getItem(KEY) ?? localStorage.getItem('jmpdesk-layout'))}
    for (const t of l.groups.flatMap(g => g.tabs)) if (t.item?.startsWith('doc:/')) t.item = 'file:' + t.item.slice(5)
    return l
  } catch {return fresh()}
}

export const layout = reactive(load())
watch(layout, () => localStorage.setItem(KEY, JSON.stringify(layout)), {deep: true})

export const selTab = g => g.tabs.find(t => t.id === g.sel)

// A group's hist: its tabs' ids, last selected last, so closing one goes
// back to where the owner was
export function select(gi, t) {
  const g = layout.groups[gi]
  layout.active = gi
  g.sel = t.id
  g.hist = [...(g.hist || []).filter(id => id !== t.id), t.id].slice(-50)
}

export function addTab(gi, item) {
  // Next to the group's current tab, else at the end
  const g = layout.groups[gi], i = g.tabs.findIndex(x => x.id === g.sel), at = i < 0 ? g.tabs.length : i + 1
  g.tabs.splice(at, 0, {id: layout.next++, item, locked: false, home: gi})
  select(gi, g.tabs[at])
}

export function closeTab(gi, t) {
  const g = layout.groups[gi], i = g.tabs.indexOf(t)
  g.tabs.splice(i, 1)
  g.hist = g.hist?.filter(id => id !== t.id)
  if (g.sel !== t.id) return
  const back = g.hist?.findLast(id => g.tabs.some(x => x.id === id))
  g.sel = back ?? g.tabs[Math.min(i, g.tabs.length - 1)]?.id ?? null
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

// An item without its lines
export const sansLines = item => item?.replace(/#L\d+(-L\d+)?$/, '')

// The group index and tab showing item (at any lines), [gi, t], if one does
export function tabOf(item) {
  for (const [gi, g] of layout.groups.entries()) {
    const t = g.tabs.find(t => sansLines(t.item) === sansLines(item))
    if (t) return [gi, t]
  }
}

// Focus the tab showing item (at any lines; it moves to item's), else open it
// in a new tab of group gi (the active group; -1: the rightmost).  Opening
// never replaces another tab's item.
export function openItem(item, gi = layout.active) {
  const f = tabOf(item)
  if (f) {
    f[1].item = item
    return select(...f)
  }
  addTab(gi < 0 ? layout.groups.length - 1 : Math.min(gi, layout.groups.length - 1), item)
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
