// Run: node --test app/test
import test from 'node:test'
import assert from 'node:assert/strict'
import {tree, layout, at, band} from '../src/lib/maplayout.js'

const W = 1600, H = 1000, eps = 1e-6

// A seeded workspace: two repos, nested folders, empty to large files
function workspace(n) {
  let seed = 7
  const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647, files = []
  const walk = (pre, d) => {
    for (let i = 0, k = 1 + rnd() * 10 | 0; i < k && files.length < n; i++)
      if (d < 4 && rnd() < .3) walk(`${pre}d${i}/`, d + 1)
      else files.push({path: `${pre}f${i}.js`, lines: rnd() ** 3 * 2000 | 0})
  }
  for (let r = 0; files.length < n; r++) walk(`repo${r}/`, 0)
  return files
}

const files = workspace(400)
const map = fs => layout(tree(fs), W, H)

// Each folder with its kids, depth first
function* folders(n) {
  if (!n.kids) return
  yield n
  for (const k of n.kids) yield* folders(k)
}

test('deterministic, whatever the input order', () => {
  const a = [...map(files)], b = [...map([...files].reverse())]
  assert.deepEqual(a, [...map(files)])
  assert.deepEqual(new Map(a), new Map(b))
})

test('kids fill their folder below its label, without overlaps', () => {
  const root = tree(files), R = layout(root, W, H)
  assert.equal(R.size, files.length + [...folders(root)].length)
  for (const n of folders(root)) {
    const r = R.get(n.path), ks = n.kids.map(k => R.get(k.path))
    const x0 = Math.min(...ks.map(k => k.x)), y0 = Math.min(...ks.map(k => k.y)),
      x1 = Math.max(...ks.map(k => k.x + k.w)), y1 = Math.max(...ks.map(k => k.y + k.h))
    // Kids tile their bounding box: areas add up and no two overlap
    const area = ks.reduce((s, k) => s + k.w * k.h, 0)
    assert.ok(Math.abs(area - (x1 - x0) * (y1 - y0)) < eps * W * H)
    for (let i = 0; i < ks.length; i++) for (let j = i + 1; j < ks.length; j++) {
      const a = ks[i], b = ks[j]
      assert.ok(a.x + a.w <= b.x + eps || b.x + b.w <= a.x + eps || a.y + a.h <= b.y + eps || b.y + b.h <= a.y + eps)
    }
    // The box is the folder less its label band and an even padding
    if (!n.path) assert.deepEqual([x0, y0, x1, y1].map(Math.round), [0, 0, W, H])
    else {
      const p = x0 - r.x
      assert.ok(r.head > 0 && p > 0)
      for (const d of [r.x + r.w - x1, r.y + r.h - y1]) assert.ok(Math.abs(d - p) < eps)
      assert.ok(Math.abs(y0 - r.y - r.head) < eps)
    }
    for (const k of n.kids) assert.equal(R.get(k.path).depth, r.depth + 1)
  }
})

test('area grows with the square root of lines', () => {
  const R = map([{path: 'r/a', lines: 100}, {path: 'r/b', lines: 400}, {path: 'r/c', lines: 0}])
  const area = p => R.get(p).w * R.get(p).h
  assert.ok(Math.abs(area('r/b') / area('r/a') - 2) < eps)
  assert.ok(Math.abs(area('r/a') / area('r/c') - 10) < eps)
})

test('a file growing by a line moves no other rectangle by more than 1%', () => {
  const base = map(files)
  for (let i = 0; i < files.length; i++) {
    const R = map(files.map((f, j) => j == i ? {...f, lines: f.lines + 1} : f))
    let worst = 0
    for (const [p, a] of base) if (p != files[i].path) {
      const b = R.get(p)
      worst = Math.max(worst, Math.abs(a.x - b.x), Math.abs(a.y - b.y),
        Math.abs(a.x + a.w - b.x - b.w), Math.abs(a.y + a.h - b.y - b.h))
    }
    assert.ok(worst < .01 * W, `${files[i].path}: ${worst}`)
  }
})

test('at finds the deepest node under a point', () => {
  const root = tree(files), R = layout(root, W, H), f = files[123], r = R.get(f.path)
  assert.equal(at(root, R, r.x + r.w / 2, r.y + r.h / 2).path, f.path)
  const d = R.get('repo0')
  assert.equal(at(root, R, d.x + d.w / 2, d.y + d.head / 2).path, 'repo0')
  assert.equal(at(root, R, -1, 0), null)
})

// The node at path p of tree root
const find = (n, p) => n.path === p ? n : n.kids?.map(k => find(k, p)).find(Boolean)
const near = (a, b) => ['x', 'y', 'w', 'h'].every(k => Math.abs(a[k] - b[k]) < eps)

test('hidden folders and files are left out, and folders left empty with them', () => {
  const base = tree(files), F = find(base, 'repo3/d6'), f = find(base, 'repo2').kids.find(k => k.file)
  const root = tree(files, undefined, [], [F.path, f.path]), R = layout(root, W, H)
  assert.equal(root.n, files.length - F.n - 1)
  assert.ok(![...R.keys()].some(p => p === f.path || p === F.path || p.startsWith(F.path + '/')))
  assert.ok(!find(tree(files, undefined, [], F.kids.map(k => k.path)), F.path))
})

test('a hidden group leaves out its members only; a band selects siblings', () => {
  const d = find(tree(files), 'repo3'), names = [d.kids[3].name, d.kids[1].name, 'none']
  const g = {dir: d.path, name: 'g', kids: names, hidden: true}
  const root = tree(files, undefined, [g]), k = find(root, d.path).kids
  assert.deepEqual(k.map(n => n.name), d.kids.filter(n => !names.includes(n.name)).map(n => n.name))
  assert.equal(root.n, files.length - d.kids[1].n - d.kids[3].n)
  // A band over two of a folder's kids selects them, not their files
  const R = layout(root, W, H), a = R.get(k[0].path), b = R.get(k[2].path)
  const x = Math.min(a.x, b.x) + eps, y = Math.min(a.y, b.y) + eps
  const s = band(root, R, {x, y, w: Math.max(a.x + a.w, b.x + b.w) - x - eps,
    h: Math.max(a.y + a.h, b.y + b.h) - y - eps})
  assert.equal(s.dir.path, d.path)
  assert.ok(s.kids.includes(k[0]) && s.kids.includes(k[2]) && s.kids.every(n => k.includes(n)))
})

test('shown and ungrouped give the layout back', () => {
  const d = find(tree(files), 'repo2'), g = {dir: d.path, name: 'g', kids: d.kids.map(k => k.name)}
  const base = map(files)
  assert.deepEqual(layout(tree(files, undefined, [g]), W, H), base)
  assert.notDeepEqual(layout(tree(files, undefined, [{...g, hidden: true}]), W, H), base)
  assert.deepEqual(layout(tree(files, undefined, [], [d.path + '/none']), W, H), base)
})
