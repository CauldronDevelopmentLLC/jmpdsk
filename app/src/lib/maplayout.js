// The project map's layout (JD-62): a pure function of the files,
// so the same code gives the same map.  Workspace, then repos as islands,
// then folders, then files; siblings keep path order.  A file's area grows
// with the square root of its lines.
//
// Ordered binary split: a folder's kids, in name order, are cut in two
// across the longer side, and each half recursively, so order reads left
// to right and top to bottom.  Where and which way to cut comes from file
// counts only (a layout of the same tree with every file the same size);
// the weights only slide the cut lines.  So the layout is continuous in the
// line counts: an edit moves cut lines in proportion, and the structure
// changes only when files are added or removed.  Cuts chosen by weight
// (squarified, Hilbert and Moore treemaps) jump when a weight crosses a
// threshold.

const PAD = .02, HEAD = .1 // of a folder's shorter side: padding, label band

// A file's weight: sqrt of its lines, empty files as one line; bulk files
// (classes in bulk, from /_map) as at most DAMP lines, so the map stays
// about code
const DAMP = 100
const sq = (lines, damp) => Math.sqrt(Math.min(Math.max(lines || 0, 1), damp ? DAMP : Infinity))
export const weight = (f, bulk) => sq(f.lines, bulk?.has(f.class))

// The folder tree of files from /_map (bulk: its bulk classes, a Set), kids
// in name order:
// {name, path, kids: [...], weight, n} for folders, {name, path, file,
// weight, n: 1} for files; n counts the files.
// Hidden: the folders and files in hidden (paths) and the members of hidden
// groups (from /_map) are left out, and folders left empty with them.
export function tree(files, bulk, groups = [], hidden = []) {
  const node = (name, path) => ({name, path, kids: [], weight: 0, n: 0})
  const root = node('', ''), dirs = new Map([['', root]])
  const up = path => path.slice(0, Math.max(0, path.lastIndexOf('/')))
  const dir = path => {
    let d = dirs.get(path)
    if (!d) dirs.set(path, d = node(path.slice(path.lastIndexOf('/') + 1), path)), dir(up(path)).kids.push(d)
    return d
  }
  for (const f of files)
    dir(up(f.path)).kids.push({name: f.path.slice(f.path.lastIndexOf('/') + 1), path: f.path, file: f,
      weight: weight(f, bulk), n: 1})
  const gone = new Set(hidden)
  const sum = d => {
    const out = new Set(groups.filter(g => g.hidden && g.dir === d.path).flatMap(g => g.kids))
    d.kids = d.kids.filter(k => !gone.has(k.path) && !out.has(k.name)).sort((a, b) => a.name < b.name ? -1 : 1)
    for (const k of d.kids) if (k.kids) sum(k)
    d.kids = d.kids.filter(k => k.n)
    for (const k of d.kids) d.n += k.n, d.weight += k.weight
  }
  sum(root)
  return root
}

// Rectangles in a w by h box: Map(path -> {x, y, w, h, depth}) for every
// folder, file and cell, parents before kids.  Folders also have head, the
// height of their label band at the top, and a padding of PAD of their
// shorter side; the root (path '') has neither and its repos fill the box.
export function layout(root, w, h) {
  const out = new Map()
  // n in x, y, w, h; sw by sh is its shape by file count, which picks the cuts
  const place = (n, x, y, w, h, sw, sh, depth) => {
    if (!n.kids) return out.set(n.path, {x, y, w, h, depth})
    const head = depth && Math.min(w, h) * HEAD
    out.set(n.path, {x, y, w, h, depth, head})
    if (depth) {
      const p = Math.min(w, h) * PAD, s = Math.min(sw, sh)
      x += p, y += head, w -= 2 * p, h -= head + p
      sw -= 2 * s * PAD, sh -= s * (HEAD + PAD)
    }
    const ks = n.kids, W = [0], C = [0]
    for (let i = 0; i < ks.length; i++) W.push(W[i] + ks[i].weight), C.push(C[i] + ks[i].n)
    const split = (lo, hi, x, y, w, h, sw, sh) => {
      if (hi - lo == 1) return place(ks[lo], x, y, w, h, sw, sh, depth + 1)
      // The cut nearest the middle file
      const half = (C[lo] + C[hi]) / 2
      let a = lo + 1, b = hi - 1
      while (a < b) {
        const m = (a + b) >> 1
        if (C[m] < half) a = m + 1
        else b = m
      }
      if (a > lo + 1 && half - C[a - 1] <= C[a] - half) a--
      const f = (W[a] - W[lo]) / (W[hi] - W[lo]), g = (C[a] - C[lo]) / (C[hi] - C[lo])
      if (sw >= sh) {
        split(lo, a, x, y, w * f, h, sw * g, sh)
        split(a, hi, x + w * f, y, w - w * f, h, sw - sw * g, sh)
      } else {
        split(lo, a, x, y, w, h * f, sw, sh * g)
        split(a, hi, x, y + h * f, w, h - h * f, sw, sh - sh * g)
      }
    }
    if (ks.length) split(0, ks.length, x, y, w, h, sw, sh)
  }
  place(root, 0, 0, w, h, w, h, 0)
  return out
}

// The deepest node of root at point x, y, or null outside the box
export function at(root, rects, x, y) {
  const inside = n => {
    const r = rects.get(n.path)
    return r && x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h
  }
  if (!inside(root)) return null
  let n = root, k
  while (n.kids && (k = n.kids.find(inside))) n = k
  return n
}

// What box b ({x, y, w, h}) selects: the deepest folder holding it and those
// of its kids b touches, siblings to group
export function band(root, rects, b) {
  const holds = n => {
    const r = n.kids && rects.get(n.path)
    return r && r.x <= b.x && r.y <= b.y && r.x + r.w >= b.x + b.w && r.y + r.h >= b.y + b.h
  }
  const touches = r => r.x < b.x + b.w && b.x < r.x + r.w && r.y < b.y + b.h && b.y < r.y + r.h
  let d = root, k
  while ((k = d.kids.find(holds))) d = k
  return {dir: d, kids: d.kids.filter(k => touches(rects.get(k.path)))}
}
