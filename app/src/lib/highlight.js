// Syntax highlighting with Shiki: its JavaScript regex engine (no wasm), each
// language loaded on first use.  Colors are CSS variables for the light and
// dark themes; style.css picks one.  Lines: <span class="line"> with a line
// number <span class="ln" data-l="N">.
import {esc} from './format.js'

// Languages Shiki knows by another name, by extension or file name
const LANGS = {h: 'cpp', hh: 'cpp', hpp: 'cpp', cc: 'cpp', cxx: 'cpp', htm: 'html', mk: 'make', cfg: 'ini',
  conf: 'ini', pyi: 'python', SConstruct: 'python', SConscript: 'python', Makefile: 'make',
  Dockerfile: 'docker', 'CMakeLists.txt': 'cmake'}

let core
const shiki = () => core ??= Promise.all([import('shiki/core'), import('shiki/engine/javascript'), import('shiki/langs')])
  .then(async ([{createHighlighterCore}, {createJavaScriptRegexEngine}, {bundledLanguagesInfo}]) => ({
    infos: bundledLanguagesInfo, hl: await createHighlighterCore({engine: createJavaScriptRegexEngine(),
      themes: [import('shiki/themes/github-light.mjs'), import('shiki/themes/github-dark.mjs')]})}))

const ln = i => `<span class="ln" data-l="${i}"></span>`
const lineNo = {line(node, i) {node.children.unshift({type: 'element', tagName: 'span',
  properties: {class: 'ln', 'data-l': i}, children: []})}}

// Plain lines, numbered as highlighted ones are
export const plain = text => '<pre class="shiki"><code>' + text.split('\n')
  .map((l, i) => `<span class="line">${ln(i + 1)}${esc(l)}</span>`).join('\n') + '</code></pre>'

// text in language k as html, with options; null when Shiki has no such language
async function color(text, k, o = {}) {
  const {hl, infos} = await shiki(), info = k && infos.find(l => l.id === k || l.aliases?.includes(k))
  if (!info) return null
  await hl.loadLanguage(info.import)
  return hl.codeToHtml(text, {lang: info.id, themes: {light: 'github-light', dark: 'github-dark'},
    defaultColor: false, tokenizeMaxLineLength: 2000, ...o})
}

// text of file path as html, numbered; plain text when Shiki has no language for it
export async function highlight(text, path) {
  const name = path.split('/').pop(), ext = name.split('.').pop()
  const k = LANGS[name] || LANGS[ext] || (name.includes('.') ? ext : '').toLowerCase()
  return await color(text, k, {transformers: [lineNo]}) ?? plain(text)
}

// Directive: markdown's fenced blocks in the element (<pre data-lang>, format.js)
// colored in place, after each render; results are cached, so a re-render
// (a streaming reply) colors them again at once
const blocks = new Map()
async function block(pre) {
  const lang = pre.dataset.lang, key = lang + '\n' + pre.textContent
  if (!blocks.has(key)) {
    if (blocks.size > 500) blocks.clear()
    blocks.set(key, await color(pre.textContent, LANGS[lang] || lang.toLowerCase()))
  }
  const html = blocks.get(key)
  if (html && pre.isConnected) pre.outerHTML = html
}
const each = el => el.querySelectorAll('pre[data-lang]').forEach(block)
export const vCode = {mounted: each, updated: each}
