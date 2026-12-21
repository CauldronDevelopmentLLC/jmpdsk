<!-- A text file in CodeMirror (loaded only when a file is edited): line
     numbers, search, undo, its language by extension.  save() writes it back
     if the file is still the version loaded (409: asks to overwrite).  Changed
     on disk by someone else: reloaded, or with unsaved edits a banner asks.
     Unsaved: its url is in unsaved (lib/files.js). -->
<script setup>
import {onBeforeUnmount, onMounted, ref, watch} from 'vue'
import {EditorView, drawSelection, highlightActiveLine, highlightActiveLineGutter, keymap,
  lineNumbers} from '@codemirror/view'
import {EditorState} from '@codemirror/state'
import {defaultKeymap, history, historyKeymap, indentWithTab} from '@codemirror/commands'
import {highlightSelectionMatches, search, searchKeymap} from '@codemirror/search'
import {HighlightStyle, bracketMatching, indentOnInput, syntaxHighlighting} from '@codemirror/language'
import {tags as t} from '@lezer/highlight'
import {changed} from '../lib/store.js'
import {unsaved} from '../lib/files.js'
import {confirm, fail} from '../lib/dialog.js'
import Icon from './Icon.vue'

const props = defineProps({url: String, path: String, lines: Array})
const HEAD = 2e6  // bytes: bigger files are not edited (CodeView shows only these)
const el = ref(), note = ref(''), conflict = ref(false)
let view, version, savedDoc, saving

// Languages by extension, each loaded on first use
const js = o => import('@codemirror/lang-javascript').then(m => m.javascript(o))
const html = () => import('@codemirror/lang-html').then(m => m.html())
const md = () => import('@codemirror/lang-markdown').then(m => m.markdown())
const yaml = () => import('@codemirror/lang-yaml').then(m => m.yaml())
const LANGS = {js, mjs: js, cjs: js, jsx: () => js({jsx: true}), ts: () => js({typescript: true}),
  tsx: () => js({jsx: true, typescript: true}), html, htm: html, md, yaml, yml: yaml,
  vue: () => import('@codemirror/lang-vue').then(m => m.vue()),
  py: () => import('@codemirror/lang-python').then(m => m.python()),
  css: () => import('@codemirror/lang-css').then(m => m.css()),
  json: () => import('@codemirror/lang-json').then(m => m.json())}

// The app's colors, as .ag-sh's
const colors = HighlightStyle.define([
  {tag: [t.keyword, t.controlKeyword, t.moduleKeyword, t.operatorKeyword], color: 'var(--w-worker)'},
  {tag: [t.string, t.special(t.string), t.regexp], color: 'var(--w-ok)'},
  {tag: [t.number, t.bool, t.null, t.atom], color: 'var(--w-store)'},
  {tag: [t.function(t.variableName), t.function(t.propertyName)], color: 'var(--w-cbang)'},
  {tag: [t.typeName, t.className, t.tagName], color: 'var(--w-saas)'},
  {tag: [t.attributeName, t.propertyName, t.definition(t.variableName)], color: 'var(--w-app)'},
  {tag: t.comment, color: 'var(--w-muted)', fontStyle: 'italic'},
  {tag: t.heading, color: 'var(--w-saas)', fontWeight: '600'},
  {tag: t.emphasis, fontStyle: 'italic'}, {tag: t.strong, fontWeight: '600'},
  {tag: t.link, color: 'var(--w-saas)', textDecoration: 'underline'},
  {tag: t.invalid, color: 'var(--w-sbx)'}])
const theme = EditorView.theme({
  '&': {flex: 1, minWidth: 0, color: 'var(--w-ink)', background: 'var(--w-surface)', fontSize: '.82rem'},
  '&.cm-focused': {outline: 0},
  '.cm-scroller': {font: 'inherit', fontFamily: 'ui-monospace, monospace', lineHeight: 1.5},
  '.cm-content': {caretColor: 'var(--w-ink)'},
  '.cm-cursor': {borderLeftColor: 'var(--w-ink)'},
  '.cm-gutters': {background: 'var(--w-surface)', color: 'var(--w-muted)', borderRight: '1px solid var(--w-rule)'},
  '.cm-activeLine, .cm-activeLineGutter': {background: 'color-mix(in srgb, var(--w-saas) 6%, transparent)'},
  '.cm-selectionBackground, &.cm-focused .cm-selectionBackground, .cm-content ::selection':
    {background: 'color-mix(in srgb, var(--w-saas) 25%, transparent) !important'},
  '.cm-selectionMatch, .cm-searchMatch': {background: 'color-mix(in srgb, var(--w-warn) 25%, transparent)'},
  '.cm-matchingBracket': {background: 'color-mix(in srgb, var(--w-ok) 25%, transparent)'},
  '.cm-panels': {background: 'var(--w-sunk)', color: 'var(--w-ink)', borderColor: 'var(--w-rule)'},
  '.cm-textfield, .cm-button': {font: 'inherit', fontSize: '.82rem', color: 'var(--w-ink)', backgroundImage: 'none',
    background: 'var(--w-surface)', border: '1px solid var(--w-rule)', borderRadius: '4px'}})

// The file as on disk: its text, or a note why it is not edited
async function fetchFile() {
  const r = await fetch(props.url + '?head=' + HEAD)
  if (!r.ok) return note.value = `${r.status} ${r.statusText}`
  const size = +r.headers.get('X-File-Size'), text = await r.text()
  if (size > HEAD) return note.value = `Too big to edit: ${(size / 1e6).toFixed(1)} MB.`
  if (text.slice(0, 8192).includes('\0')) return note.value = 'Binary file: not editable.'
  version = r.headers.get('X-File-Version')
  return text
}

// The editor's state: the text, its line ends kept, and the editor's parts
function state(doc, lang) {
  return EditorState.create({doc, extensions: [EditorState.lineSeparator.of(doc.includes('\r\n') ? '\r\n' : '\n'),
    lineNumbers(), highlightActiveLineGutter(), highlightActiveLine(),
    history(), drawSelection(), indentOnInput(), bracketMatching(), highlightSelectionMatches(), search({top: true}),
    syntaxHighlighting(colors), theme, lang || [], EditorView.updateListener.of(u => u.docChanged && mark()),
    keymap.of([{key: 'Mod-s', run: () => (save(), true), preventDefault: true}, indentWithTab,
      ...defaultKeymap, ...historyKeymap, ...searchKeymap])]})
}
const mark = () => view.state.doc.eq(savedDoc) ? unsaved.delete(props.url) : unsaved.set(props.url, save)

onMounted(async () => {
  const [text, lang] = await Promise.all([fetchFile(), LANGS[props.path.split('.').pop().toLowerCase()]?.()])
  if (typeof text !== 'string') return
  view = new EditorView({parent: el.value, state: state(text, lang)})
  savedDoc = view.state.doc
  const d = view.state.doc, [a, b] = (props.lines || []).map(l => Math.min(l, d.lines))
  if (a) view.dispatch({selection: {anchor: d.line(a).from, head: d.line(b).to},
    effects: EditorView.scrollIntoView(d.line(a).from, {y: 'center'})})
  view.focus()
})
onBeforeUnmount(() => {
  view?.destroy()
  unsaved.delete(props.url)
})

// Drop my changes for the file on disk
async function reload() {
  conflict.value = false
  const text = await fetchFile()
  if (typeof text !== 'string') return
  view.dispatch({changes: {from: 0, to: view.state.doc.length, insert: text}})
  savedDoc = view.state.doc
  mark()
}

// Write; force: without If-Match, over whatever is on disk.  Its status.
async function put(force) {
  const doc = view.state.doc, headers = version && !force ? {'If-Match': version} : {}
  const r = await fetch(props.url, {method: 'PUT', body: doc.toString(), headers}), j = await r.json().catch(() => ({}))
  if (r.ok) [version, savedDoc, conflict.value] = [j.version, doc, false]
  else if (r.status !== 409) fail(j.error || `${r.status} ${r.statusText}`)
  mark()
  return r.status
}
const once = force => (saving = put(force)).finally(() => saving = null)

// Save if the file is still the version loaded, else after asking
async function save() {
  if (!view || saving) return
  if (await once() === 409 && await confirm('The file changed on disk since you loaded it. Overwrite it?',
    'Overwrite')) await once(true)
}
defineExpose({save})

// Changed on disk, not by my last save (its version): reloads, or asks if I have unsaved edits
watch(changed, async paths => {
  if (!view || !paths.includes(decodeURIComponent(props.url))) return
  await saving
  const r = await fetch(props.url + '?head=0')
  if (r.headers.get('X-File-Version') === version) return
  unsaved.has(props.url) ? conflict.value = true : reload()
})
</script>

<template>
  <div v-if="conflict" class="ag-banner"><Icon n="alert"/>Changed on disk.
    <button class="ag-btn" @click="reload">Reload (drop my changes)</button>
    <button class="ag-btn" @click="conflict = false">Keep mine</button></div>
  <p v-if="note" class="ag-mut note">{{ note }} <a :href="url" target="_blank">Raw file</a></p>
  <div v-else ref="el" class="edit"></div>
</template>

<style scoped>
.edit { flex: 1; min-height: 0; display: flex; background: var(--w-surface); }
.note { margin: .5rem 1rem; font-size: .85rem; }
.ag-banner .ag-btn { padding: 1px 10px; }
</style>
