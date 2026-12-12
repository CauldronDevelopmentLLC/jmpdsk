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

// text of file path as html; plain text when Shiki has no language for it
export async function highlight(text, path) {
  const {hl, infos} = await shiki(), name = path.split('/').pop(), ext = name.split('.').pop()
  const k = LANGS[name] || LANGS[ext] || (name.includes('.') ? ext : '').toLowerCase()
  const info = k && infos.find(l => l.id === k || l.aliases?.includes(k))
  if (!info) return plain(text)
  await hl.loadLanguage(info.import)
  return hl.codeToHtml(text, {lang: info.id, themes: {light: 'github-light', dark: 'github-dark'},
    defaultColor: false, tokenizeMaxLineLength: 2000, transformers: [lineNo]})
}
