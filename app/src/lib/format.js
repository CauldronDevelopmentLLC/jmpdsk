// Text helpers: escaping, ages, tool summaries, small markdown, shell highlighting
import I from './icons.js'
export const esc = s => String(s ?? '').replace(/[&<>"]/g, c =>
  ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c])
export const base = p => String(p || '').split('/').pop()
// f cached per input while dep() gives the same value.  dep is read on every
// call, so a render that calls it still follows it.  For text passes a long
// transcript would rerun on each render.
export function memo(f, dep) {
  let cache = new Map(), d
  return s => {
    const n = dep()
    if (n !== d || 2000 < cache.size) {cache = new Map(); d = n}
    let r = cache.get(s)
    if (r === undefined) cache.set(s, r = f(s))
    return r
  }
}

export const ago = t => {
  const s = Math.max(0, Date.now() / 1000 - t)
  return s < 60 ? `${s | 0}s` : s < 3600 ? `${s / 60 | 0}m` :
    s < 86400 ? `${s / 3600 | 0}h` : `${s / 86400 | 0}d`
}

// Time since t: "45s", "2m 13s", "1h 5m"
export const dur = t => {
  const s = Math.max(0, Date.now() / 1000 - t) | 0
  return s < 60 ? `${s}s` : s < 3600 ? `${s / 60 | 0}m ${s % 60}s` : `${s / 3600 | 0}h ${s / 60 % 60 | 0}m`
}

export const kTok = n => n < 1e3 ? n : n < 1e6 ? `${Math.round(n / 1e3)}k` : `${(n / 1e6).toFixed(2)}M`

// Fill color for p percent: green through yellow to red
export const heat = p => `hsl(${140 * (1 - Math.min(100, p) / 100)} 70% 45%)`

// One line for a tool call: "Edit cam-design.html", "Bash: <description>"
export function summary(name, i) {
  i = i || {}
  if (name === 'AskUserQuestion' && i.questions)
    return 'AskUserQuestion: ' + (i.questions[0]?.header || i.questions[0]?.question || '')
  if (i.file_path || i.notebook_path) return `${name} ${base(i.file_path || i.notebook_path)}`
  const s = (name === 'Bash' && i.description) || i.command || i.description ||
    i.pattern || i.url || i.query || i.skill || i.prompt ||
    Object.values(i).find(v => typeof v === 'string') || ''
  return name + (s ? ': ' + String(s).split('\n')[0].slice(0, 120) : '')
}

export const fields = i => Object.entries(i || {}).map(([k, v]) =>
  `${k}: ${typeof v === 'string' ? v : JSON.stringify(v)}`).join('\n')

// A tool call's input: a Bash command highlighted (sh), the other fields (body)
export function toolInput(name, i) {
  const {command, description, ...rest} = i || {}
  return name === 'Bash' && command ? {sh: shell(command), body: fields(rest)} : {body: fields(i)}
}

export const resultText = c => typeof c === 'string' ? c : (c || []).map(b =>
  b.type === 'text' ? b.text : `[${b.type}]`).join('\n')

// Image paths in escaped text become links that open the image in a dialog;
// with file, its base name (as in "Read agents.png") links to that file
const IMG = /\.(?:png|jpe?g|gif|webp|svg)$/i
const imgLink = (path, text) =>
  `<a class="ag-img" href="/_image?path=${encodeURIComponent(path)}">${text}</a>`
export function linkImages(html, file) {
  if (file && IMG.test(file)) {
    const b = esc(base(file)), i = html.lastIndexOf(b)
    return i < 0 ? html : html.slice(0, i) + imgLink(file, b) + html.slice(i + b.length)
  }
  return html.replace(/(\/[\w./-]+\.(?:png|jpe?g|gif|webp|svg))\b/gi, m => imgLink(m, m))
}

// Shell syntax highlighting: commands, keywords, flags, strings, variables,
// operators and comments
const SH_KEYWORDS = new Set(('if then else elif fi for while until do done case esac in ' +
  'function return export local set exit').split(' '))
const SH_TOKEN = new RegExp([
  /(?<comment>(?<=^|\s)#[^\n]*)/, /(?<str>'[^']*'|"(?:\\.|[^"\\])*")/,
  /(?<var>\$\{[^}]*\}|\$\(|\$[\w?@#*!]+)/, /(?<op>\|\||&&|;;|[|;&<>()]+|\n)/,
  /(?<word>[^\s'"$|;&<>()#]+(?:#[^\s'"$|;&<>()]*)*)/, /(?<space>[ \t]+|\\\n|.)/,
].map(r => r.source).join('|'), 'gs')

export function shell(text) {
  let out = '', start = true
  for (const m of text.matchAll(SH_TOKEN)) {
    const [k, v] = Object.entries(m.groups).find(([, v]) => v !== undefined)
    let cls = {comment: 'c', str: 's', var: 'v', op: 'o'}[k]
    if (k === 'word') {
      if (SH_KEYWORDS.has(v)) cls = 'k'
      else if (start && !/=/.test(v)) {cls = 'x'; start = false}
      else if (/^-/.test(v)) cls = 'f'
      else if (/^\d+$/.test(v)) cls = 'n'
      if (cls === 'k') start = /^(if|then|else|elif|do|while|until)$/.test(v)
    } else if (k === 'op') start = v !== ')' && v !== '>' && v !== '>>' && !/^\d?>/.test(v)
    else if (k === 'var' && v === '$(') start = true
    out += cls ? `<span class="sh-${cls}">${esc(v)}</span>` : esc(v)
  }
  return out
}

// Small markdown: fenced code, headings, tables, lists, quotes, paragraphs;
// inline code, bold, italic, images and links.  Input is escaped first.  img(src)
// resolves an image's other srcs (e.g. names); http(s) and same-origin paths
// stand.  An image is a link that opens the image dialog.
// Code spans: a run of backticks to the next run as long, one space trimmed
// at each end (CommonMark); held out so nothing inside them is formatted
export function inline(t, img) {
  const code = []
  return esc(t).replace(/(`+)(?!`)([\s\S]*?[^`])\1(?!`)/g, (m, ticks, c) =>
    `\0${code.push(c.replace(/^ ([\s\S]*) $/, '$1')) - 1}\0`)
  .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
  .replace(/(^|[^*\w])\*([^*\s][^*]*)\*(?!\w)/g, '$1<i>$2</i>')
  .replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (m, t, u) => {
    u = /^(https?:\/\/|\/(?!\/))/.test(u) ? u : img?.(u)
    return u ? `<a class="ag-img" href="${u}"><img src="${u}" alt="${t}"></a>` : m
  })
  .replace(/(?<!!)\[([^\]]+)\]\(([^)\s]+)\)/g, (m, t, u) =>
    /^(https?:|\/|#|[\w.-]+(\/|$))/.test(u) ? `<a href="${u}" target="_blank">${t}</a>` : m)
  .replace(/\0(\d+)\0/g, (m, i) => `<code>${code[i]}</code>`)
}

// The one markdown renderer: docs, issues and transcripts; styled by .md in
// style.css.  soft: source line breaks are soft (docs), else <br>; img: as inline's
export function markdown(text, soft = false, img) {
  const out = [], lines = text.split('\n'), span = t => inline(t, img)
  const cells = l => l.trim().replace(/^\||\|$/g, '').split('|').map(c => span(c.trim()))
  // GitHub-style ids, so #anchors in links work
  const heading = (n, t) => out.push(`<h${n} id="${esc(t.toLowerCase().replace(/[^\w\s-]/g, '')
    .trim().replace(/\s+/g, '-'))}">${span(t)}</h${n}>`)
  for (let i = 0; i < lines.length;) {
    const l = lines[i]
    if (/^\s*```/.test(l)) {
      const code = [], lang = l.trim().slice(3).trim().split(/\s/)[0]  // highlight.js vCode colors it
      while (++i < lines.length && !/^\s*```/.test(lines[i])) code.push(lines[i])
      // App.vue's click handler copies it; highlight.js colors the pre in place
      out.push(`<div class="code"><button class="ag-icon code-copy" title="Copy">${I.copy}</button>` +
        `<pre${lang ? ` data-lang="${esc(lang)}"` : ''}>${esc(code.join('\n'))}</pre></div>`); i++
    } else if (/^#{1,6}\s/.test(l)) {
      heading(l.match(/^#+/)[0].length, l.replace(/^#+\s*/, '')); i++
    } else if (l.trim() && /^\s{0,3}(=+|-+)\s*$/.test(lines[i + 1] || '')) {
      heading(lines[i + 1].includes('=') ? 1 : 2, l.trim()); i += 2  // Setext: underlined
    } else if (/^\s*\|/.test(l) && /^\s*\|?\s*:?-+/.test(lines[i + 1] || '')) {
      const head = cells(l), body = []
      for (i += 2; i < lines.length && /^\s*\|/.test(lines[i]); i++) body.push(cells(lines[i]))
      out.push('<table><tr>' + head.map(c => `<th>${c}</th>`).join('') + '</tr>' +
        body.map(r => '<tr>' + r.map(c => `<td>${c}</td>`).join('') + '</tr>').join('') + '</table>')
    } else if (/^\s*([-*]|\d+\.)\s/.test(l)) {
      // A list; deeper indentation nests
      const stack = []
      for (; i < lines.length && (/^\s*([-*]|\d+\.)\s/.test(lines[i]) ||
          (/^\s{2,}\S/.test(lines[i]) && stack.length)); i++) {
        const m = lines[i].match(/^(\s*)([-*]|\d+\.)\s+(.*)$/)
        if (!m) {out.push(' ' + span(lines[i].trim())); continue}
        const depth = m[1].length, tag = /\d/.test(m[2]) ? 'ol' : 'ul'
        while (stack.length && depth < stack.at(-1).depth) out.push(`</li></${stack.pop().tag}>`)
        if (!stack.length || depth > stack.at(-1).depth) {stack.push({depth, tag}); out.push(`<${tag}><li>`)}
        else out.push('</li><li>')
        out.push(span(m[3]))
      }
      while (stack.length) out.push(`</li></${stack.pop().tag}>`)
    } else if (/^>\s?/.test(l)) {
      const q = []
      for (; i < lines.length && /^>\s?/.test(lines[i]); i++) q.push(lines[i].replace(/^>\s?/, ''))
      out.push(`<blockquote>${markdown(q.join('\n'), soft, img)}</blockquote>`)
    } else if (!l.trim()) i++
    else {
      const p = []
      for (; i < lines.length && lines[i].trim() && !/^\s{0,3}(=+|-+)\s*$/.test(lines[i + 1] || '') &&
          !/^(\s*```|#{1,6}\s|\s*\||\s*([-*]|\d+\.)\s|>)/.test(lines[i]); i++)
        p.push(span(lines[i]))
      out.push(`<p>${p.join(soft ? ' ' : '<br>')}</p>`)
    }
  }
  return out.join('')
}

// A cron schedule in words where easy, else the cron text
export function cronText(cron) {
  const f = String(cron || '').trim().split(/\s+/)
  if (f.length !== 5) return cron
  const [m, h, dom, mon, dow] = f, rest = dom === '*' && mon === '*' && dow === '*'
  const every = (n, one, many) => n === 1 ? `every ${one}` : `every ${n} ${many}`
  let n
  if (rest && h === '*' && (m === '*' || (n = m.match(/^\*\/(\d+)$/))))
    return every(n ? +n[1] : 1, 'minute', 'min')
  if (rest && /^\d+$/.test(m) && (h === '*' || (n = h.match(/^\*\/(\d+)$/))))
    return every(n ? +n[1] : 1, 'hour', 'h') + ` at :${m.padStart(2, '0')}`
  if (rest && /^\d+$/.test(m) && /^\d+$/.test(h))
    return `daily at ${h.padStart(2, '0')}:${m.padStart(2, '0')}`
  return cron
}

// Seconds until t as "3m 12s", "1h 4m"
export function until(t) {
  const s = Math.max(0, t - Date.now() / 1000 | 0)
  return s < 60 ? `${s}s` : s < 3600 ? `${s / 60 | 0}m ${s % 60}s` :
    s < 86400 ? `${s / 3600 | 0}h ${(s % 3600) / 60 | 0}m` : `${s / 86400 | 0}d ${(s % 86400) / 3600 | 0}h`
}
