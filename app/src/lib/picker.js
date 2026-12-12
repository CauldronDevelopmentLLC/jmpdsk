// Completion in a textarea (shown by PickList.vue): what a source's re matches
// before the caret, not in code, lists the items its find gives for $1;
// picking one puts its ins in place of the match.  While the list shows it
// takes the arrow, Tab, Enter and Escape keys.  An item: {key, b (bold),
// t, m (muted), s (state pill), d (description), ins}.
import {computed, nextTick, reactive, ref, shallowRef, toValue, watch} from 'vue'
import {search, stateText, workText} from './issues.js'
import {fileRef, findFiles} from './files.js'

// "#word": issues, repo's (a value, ref or getter) first; the ref goes in
export const issueSource = repo => ({re: /(?<=^|\s)#([\w-]*)$/, find: w => search(w, toValue(repo))
  .then(l => l.map(i => ({key: i.ref, b: i.ref, t: i.title, s: workText(i) || stateText(i), ins: i.ref + ' '})))})
// "@words": repo files by path, repo's first; repo/path goes in
export const fileSource = repo => ({re: /(?<=^|\s)@(\S*)$/, find: q => findFiles(q, toValue(repo))
  .then(l => l.map(f => ({key: fileRef(f.repo, f.path), b: f.path.split('/').pop(), m: fileRef(f.repo, f.path),
    ins: fileRef(f.repo, f.path) + ' '})))})

export function usePicker(text, ta, sources) {
  const caret = ref(0), sel = ref(0), off = ref(false), items = shallowRef([])
  const track = () => caret.value = ta.value.selectionEnd
  // The source and its match before the caret; none in code (an odd number of backticks before)
  const at = computed(() => {
    const s = text.value.slice(0, caret.value)
    if (s.split('`').length % 2) for (const src of sources) {
      const m = s.match(src.re)
      if (m) return {src, m}
    }
  })
  let seq = 0
  watch(() => at.value?.m[0], async () => {
    sel.value = 0
    off.value = false
    const a = at.value, n = ++seq, l = a ? await a.src.find(a.m[1]) : []
    if (n === seq) items.value = l
  })
  const hits = computed(() => off.value || !at.value ? [] : items.value)

  function pick(it) {
    const b = caret.value, a = b - at.value.m[0].length, c = a + it.ins.length
    text.value = text.value.slice(0, a) + it.ins + text.value.slice(b)
    nextTick(() => {ta.value.focus(); ta.value.setSelectionRange(c, c); track()})
  }

  function key(e) {
    const l = hits.value, k = {ArrowDown: 1, ArrowUp: -1}[e.key]
    if (!l.length || e.isComposing) return
    if (k) sel.value = (sel.value + k + l.length) % l.length
    else if (e.key === 'Tab' || (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey)) pick(l[sel.value])
    else if (e.key === 'Escape') off.value = true
    else return
    e.preventDefault()
    e.stopImmediatePropagation()
  }

  // Capture: keys reach the list before the textarea's own handlers
  watch(ta, el => {
    if (!el) return
    el.addEventListener('keydown', key, true)
    for (const t of ['input', 'keyup', 'click']) el.addEventListener(t, track)
  })
  return reactive({hits, sel, pick})
}
