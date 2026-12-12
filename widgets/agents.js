// Live view of the Claude Code sessions and agents on this machine (serve.py).
//   <div data-agents="page"></div>  agents.html: tree on the left, the selected
//                                   agent's details and live transcript on the right
//   <div data-agents></div>         in a doc: the running ones; a click opens agents.html
// Status lines come from docs/status and match agents by description.
(() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c])
  const base = p => String(p || '').split('/').pop()
  const ago = t => {
    const s = Math.max(0, Date.now() / 1000 - t)
    return s < 60 ? `${s | 0}s` : s < 3600 ? `${s / 60 | 0}m` :
      s < 86400 ? `${s / 3600 | 0}h` : `${s / 86400 | 0}d`
  }
  const MAX = 3000

  document.head.insertAdjacentHTML('beforeend', `<style>
/* Only the tree and the transcript scroll, each on its own */
.ag-page { display: grid; grid-template: auto 1fr / minmax(16rem, 24rem) 1fr; height: 100vh;
  overflow: hidden; }
.ag-usage { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 6px 24px; align-items: center;
  padding: .5rem 1rem; border-bottom: 1px solid var(--w-rule); font-size: .85rem; }
.ag-use { display: flex; gap: 8px; align-items: center; }
.ag-use .pg-bar { width: 10rem; flex: none; }
.ag-use i[data-hi=true], .ag-ctx i[data-hi=true] { background: var(--w-warn); }
.ag-tree { overflow: auto; min-height: 0; padding: .75rem .5rem; border-right: 1px solid var(--w-rule);
  font-size: .88rem; }
.ag-tree h1 { font-size: 1.15rem; margin: 0 .5rem .6rem; display: flex; align-items: baseline;
  justify-content: space-between; }
.ag-hide { font-size: .8rem; font-weight: 400; color: var(--w-muted); cursor: pointer; }
.ag-node { display: grid; grid-template-columns: 1fr auto 2.6rem; gap: 8px; align-items: center;
  padding: 3px 6px; border-radius: 4px; cursor: pointer; }
.ag-node:hover { background: color-mix(in srgb, currentColor 6%, transparent); }
.ag-node.sel { background: color-mix(in srgb, var(--w-saas) 18%, transparent); }
.ag-node.agent { padding-left: 1.4rem; }
.ag-node > span:first-child { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ag-node.session > span:first-child { font-weight: 600; }
.ag-node[data-s=finished], .ag-node[data-s=ended] { opacity: .7; }
.ag-age { text-align: right; color: var(--w-muted); font-size: .8rem; }
.ag-busy { color: var(--w-warn); white-space: nowrap; }
.ag-busyline { color: var(--w-warn); font: .82rem ui-monospace, monospace; margin: 2px 0 4px; }
.ag-ctx { grid-column: 1 / -1; height: 3px; border-radius: 2px; margin-top: -1px;
  background: color-mix(in srgb, currentColor 10%, transparent); overflow: hidden; }
.ag-ctx i { display: block; height: 100%; background: var(--w-saas); }
.ag-ctx i[data-hi=true] { background: var(--w-warn); }
.ag-main { display: flex; flex-direction: column; min-width: 0; min-height: 0; overflow: hidden; padding: .75rem 1.25rem; gap: .5rem; }
.ag-main h2 { margin: 0; font-size: 1.15rem; display: flex; gap: 10px; align-items: center; }
.ag-meta { display: grid; grid-template-columns: auto 1fr; gap: 2px 12px; font-size: .85rem; }
.ag-meta dt { color: var(--w-muted); }
.ag-meta dd { margin: 0; overflow-wrap: anywhere; }
.ag-mut { color: var(--w-muted); }
.ag-mono { font-family: ui-monospace, monospace; font-size: .82rem; }
.ag-tx { flex: 1; min-height: 0; overflow: auto; padding: 6px 8px;
  background: var(--w-sunk); border-radius: 4px; font-size: .85rem; }
.ag-msg { white-space: pre-wrap; margin: 6px 0; }
.ag-msg.user { border-left: 3px solid var(--w-app); padding-left: 8px; }
.ag-msg.assistant { white-space: normal; }
.ag-msg.assistant p { margin: .35rem 0; }
.ag-msg.assistant .ag-h { font-weight: 700; }
.ag-msg.assistant ul, .ag-msg.assistant ol { margin: .25rem 0; padding-left: 1.4rem; }
.ag-msg.assistant code { font-size: .85em; padding: 0 3px; border-radius: 3px; background: var(--w-surface); }
.ag-msg.assistant pre { margin: .35rem 0; }
.ag-msg.assistant blockquote { margin: .35rem 0; padding-left: .75rem; border-left: 3px solid var(--w-rule); }
.ag-md-t { border-collapse: collapse; margin: .35rem 0; font-size: .82rem; }
.ag-md-t th, .ag-md-t td { border: 1px solid var(--w-rule); padding: 2px 6px; text-align: left; vertical-align: top; }
.ag-tx details { margin: 2px 0; }
.ag-tx summary { cursor: pointer; font-family: ui-monospace, monospace; font-size: .8rem;
  color: var(--w-muted); }
.ag-tx pre { white-space: pre-wrap; word-break: break-word; margin: 4px 0 4px 1rem;
  padding: 4px 6px; background: var(--w-surface); border-radius: 3px; font-size: .78rem; }
.ag-tx pre.err { color: var(--w-sbx); }
.ag-more { font-size: .75rem; margin-left: 1rem; }
.ag-sh .sh-x { color: var(--w-saas); font-weight: 600; }
.ag-sh .sh-k { color: var(--w-worker); font-weight: 600; }
.ag-sh .sh-f { color: var(--w-cbang); }
.ag-sh .sh-s { color: var(--w-ok); }
.ag-sh .sh-v { color: var(--w-app); }
.ag-sh .sh-o { color: var(--w-sbx); }
.ag-sh .sh-n { color: var(--w-store); }
.ag-sh .sh-c { color: var(--w-muted); font-style: italic; }
.ag-dlg { padding: 0; border: 0; border-radius: 6px; max-width: min(95vw, 60rem); max-height: 95vh;
  background: var(--w-surface); color: var(--w-ink); overflow: auto; }
.ag-dlg:has(> img) { max-width: 95vw; cursor: zoom-out; }
.ag-dlg .ag-ask { margin: 0; padding: 1.25rem 1.5rem; width: min(90vw, 44rem); }

.ag-dlg::backdrop { background: rgb(0 0 0 / .6); }
.ag-dlg img { display: block; max-width: 95vw; max-height: 95vh; }
.ag-ask { display: flex; flex-direction: column; gap: 1.25rem; }
.ag-q { display: flex; flex-direction: column; gap: 6px; }
.ag-chip { align-self: flex-start; font-size: .72rem; font-weight: 600; letter-spacing: .03em;
  text-transform: uppercase; padding: 1px 8px; border-radius: 10px; color: var(--w-saas);
  background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.ag-qt { font-size: 1rem; font-weight: 600; margin-bottom: 4px; }
.ag-opt { display: flex; gap: 10px; padding: 8px 12px; border: 1px solid var(--w-rule);
  border-radius: 6px; }
.ag-opt.pick { border-color: var(--w-saas); background: color-mix(in srgb, var(--w-saas) 10%, transparent);
  box-shadow: inset 3px 0 0 var(--w-saas); }
.ag-n { flex: none; width: 1.4rem; height: 1.4rem; border-radius: 50%; display: grid; place-items: center;
  font-size: .75rem; color: var(--w-muted); border: 1px solid var(--w-rule); }
.ag-opt.pick .ag-n { color: var(--w-surface); background: var(--w-saas); border-color: var(--w-saas); }
.ag-ol { font-weight: 600; }
.ag-od { color: var(--w-muted); font-size: .88rem; }
.ag-opt pre { margin: 6px 0 0; }
.ag-note { font-size: .88rem; padding: 6px 10px; border-radius: 6px; background: var(--w-sunk); }
.ag-asklink { color: var(--w-saas); }
.ag-dlg { padding: 0; border: 0; border-radius: 6px; max-width: min(95vw, 60rem); max-height: 95vh;
  background: var(--w-surface); color: var(--w-ink); overflow: auto; }
.ag-dlg:has(> img) { max-width: 95vw; cursor: zoom-out; }
.ag-dlg .ag-ask { margin: 0; padding: 1.25rem 1.5rem; width: min(90vw, 44rem); }

.ag-dlg::backdrop { background: rgb(0 0 0 / .6); }
.ag-dlg img { display: block; max-width: 95vw; max-height: 95vh; }
.ag-ask { margin: 4px 0 4px 1rem; padding: 6px 10px; background: var(--w-surface); border-radius: 4px; }
.ag-q + .ag-q { margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--w-rule); }
.ag-q ol { margin: 4px 0 0; padding-left: 1.4rem; }
.ag-q li { margin: 2px 0; }
.ag-chip { font-size: .72rem; padding: 0 6px; margin-right: 6px; border-radius: 8px;
  background: color-mix(in srgb, var(--w-saas) 20%, transparent); }
.ag-list .ag-node { max-width: 40rem; }
.ag-page [hidden] { display: none !important; }
.ag-icon { display: inline-grid; place-items: center; padding: 3px; border: 0; border-radius: 4px;
  background: none; color: var(--w-muted); cursor: pointer; font: inherit; }
.ag-icon:hover { color: var(--w-ink); background: color-mix(in srgb, currentColor 12%, transparent); }
.ag-tree h1 > span { display: flex; gap: 6px; align-items: center; }
.ag-rm .ag-node { grid-template-columns: 1fr auto 2.6rem 1.4rem; }
.ag-act { visibility: hidden; padding: 1px; }
.ag-node:hover .ag-act, .ag-node.sel .ag-act { visibility: visible; }
.ag-qm { display: inline-grid; place-items: center; width: 1.05rem; height: 1.05rem; margin-right: 5px;
  border-radius: 50%; background: var(--w-warn); color: var(--w-surface); font-size: .7rem; }
.ag-grp { display: flex; gap: 4px; align-items: center; margin: .9rem 4px .25rem; cursor: pointer;
  font-size: .75rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; color: var(--w-muted); }
.ag-grp.fold svg, .ag-askp.fold .ag-fold svg { transform: rotate(-90deg); }
.ag-stat { font-size: .82rem; max-height: 6.5em; overflow: auto; }
.ag-infod { padding: 1rem 1.5rem 1.25rem; width: min(90vw, 40rem); }
.ag-infod h3, .ag-form h3 { margin: 0 0 .6rem; font-size: 1.05rem; }
.ag-msg.err { color: var(--w-sbx); white-space: pre-wrap; }
.ag-partial:empty, .ag-msg.err:empty { display: none; }
.ag-btn { padding: 4px 14px; border: 1px solid var(--w-rule); border-radius: 5px; cursor: pointer;
  background: var(--w-surface); color: var(--w-ink); font: inherit; font-size: .85rem; }
.ag-btn.pri { background: var(--w-saas); border-color: var(--w-saas); color: var(--w-surface); }
.ag-btn.stop { background: var(--w-sbx); border-color: var(--w-sbx); color: var(--w-surface); }
.ag-btn:disabled { opacity: .5; cursor: default; }
.ag-btns { display: flex; gap: 8px; justify-content: flex-end; align-items: center; margin-top: 10px; }
.ag-btns .ag-mut { margin-right: auto; font-size: .82rem; }
.ag-page select, .ag-form input, .ag-form textarea, .ag-askp input, .ag-askp textarea {
  font: inherit; font-size: .82rem; color: var(--w-ink); background: var(--w-surface);
  border: 1px solid var(--w-rule); border-radius: 4px; padding: 2px 4px; }
.ag-in { position: relative; display: flex; flex-direction: column; gap: 6px; padding: 6px 8px;
  border: 1px solid var(--w-rule); border-radius: 6px; }
.ag-in:focus-within { border-color: var(--w-saas); }
.ag-in textarea { resize: none; border: 0; outline: 0; padding: 2px; background: none; color: inherit;
  font: inherit; font-size: .9rem; max-height: 40vh; overflow: auto; }
.ag-bar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.ag-run { margin-left: auto; font-size: .82rem; color: var(--w-muted); }
.ag-run.err { color: var(--w-sbx); }
.ag-run[data-s=run]::before { content: ""; display: inline-block; width: 8px; height: 8px; margin-right: 6px;
  border-radius: 50%; background: var(--w-saas); animation: ag-pulse .8s infinite alternate; }
@keyframes ag-pulse { to { opacity: .2; } }
.ag-cmds { position: absolute; bottom: 100%; left: 0; margin-bottom: 4px; width: min(36rem, 100%);
  max-height: 50vh; overflow: auto; z-index: 5; background: var(--w-surface);
  border: 1px solid var(--w-rule); border-radius: 6px; box-shadow: 0 4px 16px rgb(0 0 0 / .25); }
.ag-cmds button { display: block; width: 100%; padding: 4px 10px; border: 0; background: none;
  color: inherit; font: inherit; font-size: .85rem; text-align: left; cursor: pointer; }
.ag-cmds button:hover { background: color-mix(in srgb, var(--w-saas) 14%, transparent); }
.ag-cmds p { margin: 6px 10px; }
.ag-askp { margin: 10px 0; border: 1px solid var(--w-saas); border-radius: 6px; background: var(--w-surface);
  font-size: .9rem; }
.ag-askh { display: flex; gap: 8px; align-items: center; padding: 6px 8px 6px 10px; cursor: pointer; }
.ag-askh .ag-mut { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ag-fold { display: inline-grid; color: var(--w-muted); }
.ag-askb { padding: 2px 14px 12px; }
.ag-askp.fold .ag-askb { display: none; }
.ag-askp .ag-ask { margin: 0; padding: 0; }
.ag-askp .ag-opt { cursor: pointer; }
.ag-askp .ag-opt:not(.pick):hover { border-color: color-mix(in srgb, var(--w-saas) 50%, var(--w-rule)); }
.ag-other input { flex: 1; border: 0; padding: 0; outline: 0; background: none; font-size: .9rem; }
.ag-notes { width: 100%; box-sizing: border-box; resize: vertical; }
.ag-form { display: flex; flex-direction: column; gap: 10px; padding: 1rem 1.5rem 1.25rem;
  width: min(90vw, 34rem); }
.ag-form p { margin: 0; }
.ag-form label { display: flex; flex-direction: column; gap: 3px; font-size: .82rem; color: var(--w-muted); }
.ag-form .ag-opts { display: flex; gap: 6px; }
</style>`)

  const svg = d => `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" ` +
    `stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`
  const I = {
    info: svg('<circle cx="8" cy="8" r="6.5"/><path d="M8 7.3v4M8 4.7v.1"/>'),
    add: svg('<path d="M8 3v10M3 8h10"/>'),
    archive: svg('<path d="M2.5 4h11M6 4V2.5h4V4M4 4l.7 9.5h6.6L12 4M6.8 6.5v4.5M9.2 6.5v4.5"/>'),
    restore: svg('<path d="M2.5 8a5.5 5.5 0 1 0 1.6-3.9M2.5 2.5v3h3"/>'),
    cmd: svg('<rect x="1.5" y="1.5" width="13" height="13" rx="2"/><path d="M10 4.5 6 11.5"/>'),
    x: svg('<path d="M4 4l8 8M12 4l-8 8"/>'),
    chev: svg('<path d="M4 6l4 4 4-4"/>'),
  }

  // One line for a tool call: "Edit design.html", "Bash: <description>"
  function summary(name, i) {
    i = i || {}
    if (name === 'AskUserQuestion' && i.questions) return 'AskUserQuestion: ' + (i.questions[0]?.header || i.questions[0]?.question || '')
    if (i.file_path || i.notebook_path) return `${name} ${base(i.file_path || i.notebook_path)}`
    const s = (name === 'Bash' && i.description) || i.command || i.description ||
      i.pattern || i.url || i.query || i.skill || i.prompt ||
      Object.values(i).find(v => typeof v === 'string') || ''
    return name + (s ? ': ' + String(s).split('\n')[0].slice(0, 120) : '')
  }

  const fields = i => Object.entries(i || {}).map(([k, v]) =>
    `${k}: ${typeof v === 'string' ? v : JSON.stringify(v)}`).join('\n')

  const resultText = c => typeof c === 'string' ? c : (c || []).map(b =>
    b.type === 'text' ? b.text : `[${b.type}]`).join('\n')

  // Image paths in escaped text become links that open the image in a dialog;
  // with file, its base name (as in "Read agents.png") links to that file
  const IMG = /\.(?:png|jpe?g|gif|webp|svg)$/i
  const imgLink = (path, text) =>
    `<a class="ag-img" href="/_image?path=${encodeURIComponent(path)}">${text}</a>`
  function linkImages(html, file) {
    if (file && IMG.test(file)) {
      const b = esc(base(file)), i = html.lastIndexOf(b)
      return i < 0 ? html : html.slice(0, i) + imgLink(file, b) + html.slice(i + b.length)
    }
    return html.replace(/(\/[\w.\/-]+\.(?:png|jpe?g|gif|webp|svg))\b/gi, m => imgLink(m, m))
  }

  addEventListener('click', e => {
    const a = e.target.closest?.('a.ag-img')
    if (!a) return
    e.preventDefault()  // also keeps a summary from toggling
    openDialog(`<img alt="" src="${esc(a.href)}">`)
  })

  // A <pre> cut at MAX characters, with a button for the rest
  function pre(text, cls) {
    const p = document.createElement('pre')
    if (cls) p.className = cls
    const show = t => p.innerHTML = linkImages(esc(t))
    show(text.length <= MAX ? text : text.slice(0, MAX) + '…')
    if (MAX < text.length) {
      const b = document.createElement('button')
      b.className = 'ag-more'
      b.textContent = `Show all ${text.length} characters`
      b.onclick = () => {show(text); b.remove()}
      return [p, b]
    }
    return [p]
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

  function shell(text) {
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
  // inline code, bold, italic and links.  Input is escaped first.
  const inline = t => esc(t)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/(^|[^*\w])\*([^*\s][^*]*)\*(?!\w)/g, '$1<i>$2</i>')
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, t, u) =>
      /^(https?:|\/|#|[\w.-]+(\/|$))/.test(u) ? `<a href="${u}" target="_blank">${t}</a>` : m)

  function markdown(text) {
    const out = [], lines = text.split('\n')
    const cells = l => l.trim().replace(/^\||\|$/g, '').split('|').map(c => inline(c.trim()))
    for (let i = 0; i < lines.length;) {
      const l = lines[i]
      if (/^\s*```/.test(l)) {
        const code = []
        while (++i < lines.length && !/^\s*```/.test(lines[i])) code.push(lines[i])
        out.push(`<pre>${esc(code.join('\n'))}</pre>`); i++
      } else if (/^#{1,6}\s/.test(l)) {
        out.push(`<p class="ag-h">${inline(l.replace(/^#+\s*/, ''))}</p>`); i++
      } else if (/^\s*\|/.test(l) && /^\s*\|?\s*:?-+/.test(lines[i + 1] || '')) {
        const head = cells(l), body = []
        for (i += 2; i < lines.length && /^\s*\|/.test(lines[i]); i++) body.push(cells(lines[i]))
        out.push('<table class="ag-md-t"><tr>' + head.map(c => `<th>${c}</th>`).join('') + '</tr>' +
          body.map(r => '<tr>' + r.map(c => `<td>${c}</td>`).join('') + '</tr>').join('') + '</table>')
      } else if (/^\s*([-*]|\d+\.)\s/.test(l)) {
        // A list; deeper indentation nests
        const stack = []
        for (; i < lines.length && (/^\s*([-*]|\d+\.)\s/.test(lines[i]) ||
            (/^\s{2,}\S/.test(lines[i]) && stack.length)); i++) {
          const m = lines[i].match(/^(\s*)([-*]|\d+\.)\s+(.*)$/)
          if (!m) {out.push(' ' + inline(lines[i].trim())); continue}
          const depth = m[1].length, tag = /\d/.test(m[2]) ? 'ol' : 'ul'
          while (stack.length && depth < stack.at(-1).depth) out.push(`</li></${stack.pop().tag}>`)
          if (!stack.length || depth > stack.at(-1).depth) {stack.push({depth, tag}); out.push(`<${tag}><li>`)}
          else out.push('</li><li>')
          out.push(inline(m[3]))
        }
        while (stack.length) out.push(`</li></${stack.pop().tag}>`)
      } else if (/^>\s?/.test(l)) {
        const q = []
        for (; i < lines.length && /^>\s?/.test(lines[i]); i++) q.push(lines[i].replace(/^>\s?/, ''))
        out.push(`<blockquote>${markdown(q.join('\n'))}</blockquote>`)
      } else if (!l.trim()) i++
      else {
        const p = []
        for (; i < lines.length && lines[i].trim() && !/^(\s*```|#{1,6}\s|\s*\||\s*([-*]|\d+\.)\s|>)/.test(lines[i]); i++)
          p.push(inline(lines[i]))
        out.push(`<p>${p.join('<br>')}</p>`)
      }
    }
    return out.join('')
  }

  // A question's header chip and text, and one numbered option card
  const qHead = q => `${q.header ? `<div class="ag-chip">${esc(q.header)}</div>` : ''}
    <div class="ag-qt">${inline(q.question)}${q.multiSelect ?
      ' <span class="ag-mut">Select all that apply</span>' : ''}</div>`
  const optHtml = (o, i, pick) => `<div class="ag-opt${pick ? ' pick' : ''}" data-l="${esc(o.label)}">
    <span class="ag-n">${i + 1}</span><div><div class="ag-ol">${esc(o.label)}</div>
    ${o.description ? `<div class="ag-od">${inline(o.description)}</div>` : ''}
    ${o.preview ? `<pre>${esc(o.preview)}</pre>` : ''}</div></div>`

  // AskUserQuestion with its answers: header, question, options with the
  // chosen ones marked, any other answer and the owner's notes
  function questionsHtml(input, ask) {
    const answers = ask?.answers || {}, notes = ask?.annotations || {}
    return '<div class="ag-ask">' + input.questions.map(q => {
      const a = answers[q.question], labels = (q.options || []).map(o => o.label)
      const picked = l => a != null && (a === l || a.split(', ').includes(l))
      const other = a != null && !labels.some(picked) ? a : ''
      const note = notes[q.question]?.notes
      return `<section class="ag-q">${qHead(q)}
        ${(q.options || []).map((o, i) => optHtml(o, i, picked(o.label))).join('')}
        ${other ? `<div class="ag-opt pick"><span class="ag-n">✎</span><div><div class="ag-ol">Other</div>
          <div class="ag-od">${esc(other)}</div></div></div>` : ''}
        ${note ? `<div class="ag-note"><b>Notes</b> ${esc(note)}</div>` : ''}
        ${a == null ? '<div class="ag-mut">Not answered yet.</div>' : ''}</section>`
    }).join('') + '</div>'
  }

  // key names what the dialog shows, for keeping it current
  function openDialog(html, key) {
    let d = document.querySelector('dialog.ag-dlg')
    if (!d) {
      d = document.createElement('dialog')
      d.className = 'ag-dlg'
      d.onclick = e => {if (e.target === d || e.target.tagName === 'IMG') d.close()}
      document.body.append(d)
    }
    if (d.open) d.close()
    d.innerHTML = html
    d.dataset.key = key || ''
    d.returnValue = ''
    d.onclose = null
    d.showModal()
    return d
  }

  // A form dialog; resolves to its FormData on OK, else nothing
  const formDialog = (html, ok) => new Promise(res => {
    const d = openDialog(`<form method="dialog" class="ag-form">${html}<div class="ag-btns">` +
      `<button class="ag-btn" value="" formnovalidate>Cancel</button>` +
      `<button class="ag-btn pri" value="ok">${esc(ok)}</button></div></form>`)
    d.onclose = () => res(d.returnValue === 'ok' && new FormData(d.firstChild))
  })
  const confirmDialog = (text, ok) => formDialog(`<p>${esc(text)}</p>`, ok)
  const fail = msg => formDialog(`<p class="ag-msg err">${esc(msg)}</p>`, 'OK')

  // POST to the remote API; errors come back as {error}
  const post = (action, body) => fetch('/_remote/' + action, {method: 'POST', body: JSON.stringify(body)})
    .then(r => /json/.test(r.headers.get('Content-Type')) ? r.json() : {error: `${r.status} ${r.statusText}`})
    .catch(e => ({error: e.message}))

  function addRecord(L, r) {
    const c = r.message && r.message.content
    const msg = (cls, text) => {
      if (!text.trim()) return
      // A slash command the user ran, and its output
      const cmd = text.match(/<command-name>([^<]*)<\/command-name>/)
      const out = text.match(/<local-command-stdout>([\s\S]*?)<\/local-command-stdout>/)
      if (cls === 'user' && (cmd || out)) {
        const d = document.createElement('div')
        d.className = 'ag-msg user'
        if (cmd) d.textContent = cmd[1] + (text.match(/<command-args>([^<]*)</)?.[1] || '')
        if (out) d.append(...pre(out[1].trim()))
        return L.log.append(d)
      }
      if (cls === 'user' && text.startsWith('<')) return
      const d = document.createElement('div')
      d.className = 'ag-msg ' + cls
      if (cls === 'assistant') d.innerHTML = markdown(text)
      else d.textContent = text
      L.log.append(d)
    }
    if (typeof c === 'string') return msg(r.type, c)
    for (const b of c || []) {
      if (b.type === 'text') msg(r.type, b.text)
      else if (b.type === 'tool_use' && b.name === 'AskUserQuestion' && b.input?.questions) {
        // The header opens the questions and answers in a dialog; the row
        // expands to the raw input and result
        const d = document.createElement('details'), q = b.input.questions[0] || {}
        d.innerHTML = `<summary>AskUserQuestion: <a class="ag-asklink" href="#">` +
          `${esc(q.header || q.question || 'questions')}</a></summary>`
        d.append(...pre(fields(b.input)))
        d.input = b.input
        d.querySelector('a').onclick = e => {e.preventDefault(); openDialog(questionsHtml(d.input, d.ask))}
        L.tools.set(b.id, d)
        L.log.append(d)
      } else if (b.type === 'tool_use') {
        const d = document.createElement('details')
        d.innerHTML = `<summary>${linkImages(esc(summary(b.name, b.input)),
          b.input?.file_path)}</summary>`
        if (b.name === 'Bash' && b.input?.command) {
          const p = document.createElement('pre')
          p.className = 'ag-sh'
          p.innerHTML = shell(b.input.command)
          const {command, description, ...rest} = b.input
          d.append(p, ...(Object.keys(rest).length ? pre(fields(rest)) : []))
        } else d.append(...pre(fields(b.input)))
        L.tools.set(b.id, d)
        L.log.append(d)
      } else if (b.type === 'tool_result') {
        const d = L.tools.get(b.tool_use_id)
        if (d?.input) d.ask = r.ask || {answers: {}}
        if (d) d.append(...pre(resultText(b.content), b.is_error ? 'err' : ''))
      }
    }
  }

  // A detached log loses its scroll position: show() puts it back
  const atEnd = L => L.box.isConnected ?
    L.box.scrollHeight - L.box.scrollTop - L.box.clientHeight < 30 : L.end
  const toEnd = L => L.box.isConnected ? L.box.scrollTop = L.box.scrollHeight : L.end = true

  // A transcript: records from the file, then the live part of a remote turn
  function newLog(x) {
    const box = document.createElement('div')
    box.className = 'ag-tx'
    box.innerHTML = '<div></div><div><div class="ag-msg assistant ag-partial"></div>' +
      '<div class="ag-msg err"></div></div>'
    const [log, live] = box.children
    return {box, log, live, partial: live.firstChild, err: live.lastChild, path: x.path, offset: -1,
      tools: new Map(), asks: new Map(), end: true}
  }

  // Fetch new transcript lines; one fetch at a time, again if asked meanwhile
  async function pull(L) {
    if (L.busy) return L.again = true
    L.busy = true
    try {
      do {
        L.again = false
        const r = await fetch(`/_log?path=${encodeURIComponent(L.path)}&offset=${L.offset}`)
        if (!r.ok) break
        const j = await r.json(), first = L.offset < 0, end = atEnd(L)
        j.lines.forEach(x => addRecord(L, x))
        // The first load starts at the newest; later ones follow only from the end
        if (first || end) toEnd(L)
        L.again ||= L.offset < j.offset && j.offset < j.size
        L.offset = j.offset
      } while (L.again)
    } finally {L.busy = false}
  }

  let state = {sessions: [], status: {}}, runs = {}
  const widgets = []

  function statusFor(desc, used) {
    const d = (desc || '').toLowerCase()
    if (!d) return
    for (const name in state.status) {
      const n = name.toLowerCase()
      if (n === d || d.includes(n) || n.includes(d)) {used.add(name); return state.status[name]}
    }
  }

  // Sessions with their agents.  Stable order: running first, then newest start
  function tree(all, hideDone, sel) {
    const out = []
    const byRun = (a, b) => (b.run - a.run) || (b.started - a.started)
    const sessions = state.sessions.map(s => Object.assign({}, s,
      {run: s.state !== 'ended', st: s.state, desc: s.title || s.id.slice(0, 8)}))
    for (const s of sessions.sort(byRun)) {
      const agents = s.agents.map(a => Object.assign({}, a, {run: !a.finished && !a.stopped,
        st: a.finished ? 'finished' : a.stopped ? 'stopped' : 'running', desc: a.desc || a.type || a.id,
        sub: true, repo: s.repo, cwd: s.cwd, session: s.desc}))
        .filter(a => !hideDone || a.run || a.id === sel).sort(byRun)
      for (const x of [s, ...agents])
        if (all || x.run) out.push(Object.assign(x, {status: statusFor(x.desc, new Set())}))
    }
    return out
  }

  // Archived sessions, newest first; read-only
  const archived = () => (state.archived || []).map(a => Object.assign({}, a,
    {st: 'archived', desc: a.title || a.id.slice(0, 8), archived: true})).sort((a, b) => b.last - a.last)

  const lastAction = x => x.tool ? summary(x.tool.name, x.tool.input) : ''
  // A tool call still running: what the agent is waiting on, and for how long
  const busyText = x => x.busy && x.tool ? `Running ${x.tool.name} for ${ago(x.busy)}: ` +
    summary(x.tool.name, x.tool.input).replace(/^[^:]*:\s*/, '') : ''

  // Context window by model, as the statusLine reports it; 1M until it has
  const windowOf = x => state.windows?.[x.model] || 1e6
  const kTok = n => n < 1e3 ? n : n < 1e6 ? `${Math.round(n / 1e3)}k` : `${(n / 1e6).toFixed(2)}M`
  const ctxPct = x => x.ctx ? Math.min(100, 100 * x.ctx / windowOf(x)) : 0
  const ctxBar = x => x.ctx ? `<span class="ag-ctx" title="Context ${kTok(x.ctx)} tokens">` +
    `<i style="width:${ctxPct(x)}%" data-hi="${ctxPct(x) > 80}"></i></span>` : '<span></span>'

  function nodeHtml(x, sel, rm) {
    const st = x.status?.at(-1)
    const tip = [busyText(x) || lastAction(x), st && 'Status: ' + st[1]].filter(Boolean).join('\n')
    // Session rows archive, archived ones restore
    const act = !rm ? '' : x.sub ? '<span></span>' : x.archived ?
      `<button class="ag-icon ag-act" data-act="restore" title="Restore">${I.restore}</button>` :
      `<button class="ag-icon ag-act" data-act="archive" title="Archive">${I.archive}</button>`
    const ask = Object.keys(runs[x.id]?.asks || {}).length ?
      '<span class="ag-qm" title="Waiting for an answer">?</span>' : ''
    return `<div class="ag-node ${x.sub ? 'agent' : 'session'}${x.id === sel ? ' sel' : ''}"
      data-id="${esc(x.id)}" data-s="${esc(x.st)}" title="${esc(tip)}">
      <span>${ask}${esc(x.desc)}</span><span class="pg-pill" data-s="${esc(x.st)}">${esc(x.st)}</span>
      <span class="ag-age">${x.busy ? `<span class="ag-busy">⏳ ${ago(x.busy)}</span>` : ago(x.last)}</span>${act}${ctxBar(x)}</div>`
  }

  // Title line, then the docs/status lines, newest first
  const headHtml = x => `<h2>${esc(x.desc)} <span class="pg-pill" data-s="${esc(x.st)}">${esc(x.st)}</span>
    <button class="ag-icon" data-act="info" title="Details">${I.info}</button></h2>
    ${busyText(x) ? `<div class="ag-busyline">⏳ ${esc(busyText(x))}</div>` : ''}
    ${(x.status || []).length ? '<div class="ag-stat">' + x.status.slice().reverse().map(s =>
      `${esc(s[1])} <span class="ag-mut">${ago(s[0])}</span>`).join('<br>') + '</div>' : ''}`

  function infoHtml(x) {
    const when = t => t ? new Date(t * 1000).toLocaleString() + ` (${ago(t)} ago)` : ''
    const rows = [['Repo', x.repo], ['Directory', x.cwd], x.sub && ['Session', x.session],
      x.type && ['Type', x.type], ['Started', when(x.started)], ['Last event', when(x.last)],
      x.ctx && ['Context', `${kTok(x.ctx)} of ${kTok(windowOf(x))} tokens` +
        ` (${ctxPct(x).toFixed(0)}%)${x.model ? ', ' + x.model : ''}`],
      ['Last action', lastAction(x)]].filter(r => r && r[1])
    return `<div class="ag-infod"><h3>${esc(x.desc)}</h3>
      <dl class="ag-meta">${rows.map(([k, v]) => `<dt>${k}</dt><dd${k === 'Last action' ?
        ' class="ag-mono"' : ''}>${esc(v)}</dd>`).join('')}</dl></div>`
  }

  // Plan limits (as the Claude Code extension shows them), token totals in tooltips
  function usageHtml() {
    const u = state.usage || {}, t = state.tokens || {}
    const toks = k => t[k] ? `\n${k === 'five_hour' ? 'Last 5 h' : 'Last 7 days'}: ` +
      `${kTok(t[k].output)} out, ${kTok(t[k].input)} in, ${kTok(t[k].cached)} cached, ` +
      `${t[k].calls} calls` : ''
    const resets = at => {
      const s = (new Date(at) - Date.now()) / 1000
      return s <= 0 ? 'resetting' : s < 86400 ? `resets in ${s / 3600 | 0}h ${(s % 3600) / 60 | 0}m` :
        'resets ' + new Date(at).toLocaleString([], {weekday: 'short', hour: '2-digit', minute: '2-digit'})
    }
    const bars = (u.limits || []).map(l => {
      const name = l.kind === 'session' ? 'Session' : l.model ? `Weekly · ${l.model}` : 'Weekly'
      const p = Math.round(l.percent ?? 0)
      const tip = `${name}: ${l.percent ?? 0}% used, ${resets(l.resets_at)}` +
        toks(l.kind === 'session' ? 'five_hour' : l.model ? '' : 'seven_day')
      return `<span class="ag-use" title="${esc(tip)}"><b>${esc(name)}</b><span class="pg-bar">` +
        `<i style="width:${p}%" data-hi="${p > 80 || l.severity !== 'normal'}"></i></span>` +
        `<span class="ag-mut">${resets(l.resets_at)}</span></span>`
    }).join('')
    return bars ? bars + `<span class="ag-mut">updated ${ago(u.updated)} ago</span>` :
      '<span class="ag-mut">Plan usage appears when the docs server has reached Anthropic.</span>'
  }

  // Model, effort and permission mode, remembered in this browser
  const OPTS = {model: ['opus', 'sonnet', 'haiku', 'fable'],
    effort: ['low', 'medium', 'high', 'xhigh', 'max'],
    mode: ['bypassPermissions', 'acceptEdits', 'default', 'plan', 'dontAsk']}
  const DEF = {model: 'opus', effort: 'high', mode: 'bypassPermissions'}
  const TIPS = {model: 'Model', effort: 'Effort', mode: 'Permission mode'}
  const selectsHtml = model => '<span class="ag-opts">' + Object.entries(OPTS).map(([k, vs]) => {
    if (k === 'model' && model && !vs.includes(model)) vs = [model, ...vs]
    const saved = localStorage.getItem('agents-' + k)
    const cur = vs.includes(saved) ? saved : k === 'model' && model || DEF[k]
    return `<select name="${k}" title="${TIPS[k]}">${vs.map(v =>
      `<option${v === cur ? ' selected' : ''}>${esc(v)}</option>`).join('')}</select>`
  }).join('') + '</span>'
  addEventListener('change', e => e.target.closest?.('.ag-opts') &&
    localStorage.setItem('agents-' + e.target.name, e.target.value))
  const optsOf = el => Object.fromEntries([...el.querySelectorAll('.ag-opts select')]
    .map(s => [s.name, s.value]))

  // An open question or tool approval of a remote turn, inline in the log.  It
  // keeps its state while the owner scrolls or looks at other sessions.
  function askPanel(id, aid, a) {
    const p = document.createElement('div'), qs = a.tool === 'AskUserQuestion' && a.input?.questions
    p.className = 'ag-askp'
    p.innerHTML = `<div class="ag-askh"><span class="ag-fold">${I.chev}</span>
      <b>${qs ? 'Question' : esc(a.tool) + '?'}</b><span class="ag-mut">${esc(qs ?
        qs.map(q => q.header || q.question).join(' · ') : a.title || summary(a.tool, a.input))}</span>
      <button class="ag-icon" data-a="deny" title="${qs ? 'Decline' : 'Deny'}">${I.x}</button></div>
      <div class="ag-askb">${qs ? '<div class="ag-ask">' + qs.map(q => `<section class="ag-q">
        ${qHead(q)}${(q.options || []).map((o, i) => optHtml(o, i)).join('')}
        <label class="ag-opt ag-other"><span class="ag-n">✎</span><input placeholder="Other"></label>
        <textarea class="ag-notes" rows="1" placeholder="Notes (optional)"></textarea></section>`)
        .join('') + '</div>' : `<pre>${esc(fields(a.input))}</pre>`}
      <div class="ag-btns"><span class="ag-mut"></span>${qs ?
        '<button class="ag-btn pri" data-a="submit">Submit</button>' :
        '<button class="ag-btn" data-a="deny">Deny</button><button class="ag-btn pri" data-a="allow">Allow</button>'}
      </div></div>`
    const sections = [...p.querySelectorAll('.ag-q')], msg = p.querySelector('.ag-btns .ag-mut')
    const reply = async body => {
      p.querySelectorAll('button').forEach(b => b.disabled = true)
      const r = await post('answer', {id, ask: aid, ...body})
      if (r.error) {msg.textContent = r.error; p.querySelectorAll('button').forEach(b => b.disabled = false)}
    }
    const submit = () => {
      const answers = {}, notes = {}
      sections.forEach((s, n) => {
        const q = qs[n].question, v = [...s.querySelectorAll('.ag-opt.pick')].map(o =>
          o.classList.contains('ag-other') ? o.querySelector('input').value.trim() : o.dataset.l)
        const note = s.querySelector('.ag-notes').value.trim()
        if (v.length) answers[q] = v.join(', ')
        if (note) notes[q] = note
      })
      if (Object.keys(answers).length < qs.length) return msg.textContent = 'Answer every question.'
      reply({answers, notes})
    }
    p.onclick = e => {
      const b = e.target.closest('[data-a]')
      if (b) return b.dataset.a === 'submit' ? submit() : reply(b.dataset.a === 'deny' ? {deny: true} : {})
      if (e.target.closest('.ag-askh')) return p.classList.toggle('fold')
      const o = e.target.closest('.ag-opt:not(.ag-other)'), s = o?.closest('.ag-q')
      if (!s) return
      if (qs[sections.indexOf(s)].multiSelect) return o.classList.toggle('pick')
      s.querySelectorAll('.ag-opt.pick').forEach(x => x.classList.remove('pick'))
      o.classList.add('pick')
    }
    // Typing an other answer picks it; in a single choice, instead of an option
    p.oninput = e => {
      const s = e.target.closest('.ag-other')?.closest('.ag-q')
      if (!s) return
      if (!qs[sections.indexOf(s)].multiSelect)
        s.querySelectorAll('.ag-opt.pick').forEach(x => x.classList.remove('pick'))
      e.target.parentNode.classList.toggle('pick', !!e.target.value.trim())
    }
    return p
  }

  // The live part of a log: streamed text, the last error, open asks
  function syncLive(L, id) {
    const r = runs[id] || {}, asks = r.asks || {}, end = atEnd(L)
    if (L.text !== (r.partial || '')) L.partial.innerHTML = markdown(L.text = r.partial || '')
    L.err.textContent = r.error || ''
    for (const [aid, p] of L.asks) if (!asks[aid]) {p.remove(); L.asks.delete(aid)}
    for (const aid in asks) if (!L.asks.has(aid)) {
      L.asks.set(aid, askPanel(id, aid, asks[aid]))
      L.live.append(L.asks.get(aid))
    }
    if (end) toEnd(L)
  }

  // Put a log in the main panel; the one it replaces keeps its scroll position
  function show(w, L) {
    const B = w.box
    if (B === L) return
    if (B) {B.top = B.box.scrollTop; B.end = atEnd(B); B.box.remove()}
    w.input.before(L.box)
    w.box = L
    L.box.scrollTop = L.end ? L.box.scrollHeight : L.top
  }

  // Sent prompts per session, for Up and Down
  const hist = id => JSON.parse(localStorage.getItem('agents-hist:' + id) || '[]')

  // The message box under the selected session's log
  function inputInit(w) {
    const el = w.input
    el.innerHTML = `<div class="ag-cmds" hidden></div>
      <textarea rows="1" placeholder="Message: Enter sends, Shift+Enter adds a line"></textarea>
      <div class="ag-bar"><button class="ag-icon" data-act="cmds" title="Slash commands">${I.cmd}</button>
      <span></span><span class="ag-run"></span><button class="ag-btn pri"></button></div>`
    const ta = w.ta = el.querySelector('textarea'), cmds = w.cmds = el.querySelector('.ag-cmds')
    ;[w.sels, w.run, w.send] = el.querySelectorAll('.ag-bar > :not(.ag-icon)')
    w.grow = () => {ta.style.height = 'auto'; ta.style.height = ta.scrollHeight + 'px'}
    ta.oninput = () => {w.grow(); if (w.err) note(w, '')}
    ta.onkeydown = e => {
      if (e.key === 'Escape') cmds.hidden = true
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {e.preventDefault(); return send(w)}
      const h = hist(w.x.id), n = ta.value.length, s = ta.selectionStart, t = ta.selectionEnd
      let v
      if (e.key === 'ArrowUp' && !s && !t && 0 < w.hi) {
        if (w.hi === h.length) w.draft = ta.value
        v = h[--w.hi]
      } else if (e.key === 'ArrowDown' && s === n && t === n && w.hi < h.length)
        v = ++w.hi === h.length ? w.draft : h[w.hi]
      else return
      e.preventDefault()
      ta.value = v
      w.grow()
      if (e.key === 'ArrowUp') ta.setSelectionRange(0, 0)
    }
    w.send.onclick = () => runs[w.x.id]?.running ?
      post('stop', {id: w.x.id}).then(r => r.error && note(w, r.error)) : send(w)
    cmds.onclick = e => {
      const b = e.target.closest('[data-c]')
      if (!b) return
      ta.setRangeText(`/${b.dataset.c} `, ta.selectionStart, ta.selectionEnd, 'end')
      cmds.hidden = true
      ta.focus()
      w.grow()
    }
    addEventListener('click', e => cmds.hidden ||
      e.target.closest('.ag-cmds, [data-act=cmds]') || (cmds.hidden = true))
  }

  function input(w, x) {
    w.input.hidden = x.sub || x.archived
    if (w.input.hidden) return
    if (w.inFor !== x.id) {  // drafts and history position per session
      if (w.inFor) w.drafts.set(w.inFor, w.ta.value)
      w.inFor = x.id
      w.ta.value = w.drafts.get(x.id) || ''
      w.sels.innerHTML = selectsHtml(x.model)
      w.hi = hist(x.id).length
      w.err = ''
      w.cmds.hidden = true
      w.grow()
    }
    const r = runs[x.id] || {}
    w.run.textContent = w.err || (r.running ? r.stopping ? 'Stopping…' : 'Running…' : '')
    w.run.className = 'ag-run' + (w.err ? ' err' : '')
    w.run.dataset.s = r.running && !w.err ? 'run' : ''
    w.send.className = 'ag-btn ' + (r.running ? 'stop' : 'pri')
    w.send.textContent = r.running ? 'Stop' : 'Send'
    w.send.disabled = !!r.stopping
  }

  const note = (w, msg) => {w.err = msg; input(w, w.x)}

  async function send(w, force) {
    const id = w.x.id, prompt = w.ta.value.trim()
    if (!prompt || runs[id]?.running) return
    const r = await post('send', {id, prompt, ...optsOf(w.input), force})
    if (r.warn === 'recent') return await confirmDialog('This session was active in the last ' +
      '3 minutes. It may be open in VS Code; messages can mix. Send anyway?', 'Send') && send(w, true)
    if (r.error) return note(w, r.error)
    const h = hist(id).filter(p => p !== prompt).concat(prompt).slice(-100)
    localStorage.setItem('agents-hist:' + id, JSON.stringify(h))
    w.drafts.delete(id)
    if (w.x.id !== id) return
    w.ta.value = w.draft = ''
    w.hi = h.length
    w.grow()
    note(w, '')
  }

  const commands = {}  // cwd -> promise of the slash command list
  async function toggleCmds(w) {
    const c = w.cmds, cwd = w.x.cwd
    c.hidden = !c.hidden
    if (c.hidden) return
    c.innerHTML = '<p class="ag-mut">Loading…</p>'
    const list = await (commands[cwd] ||= fetch('/_remote/commands?cwd=' + encodeURIComponent(cwd))
      .then(r => r.json()).catch(e => ({error: e.message})))
    if (list.error) delete commands[cwd]
    c.innerHTML = list.error ? `<p class="ag-msg err">${esc(list.error)}</p>` : list.map(m =>
      `<button data-c="${esc(m.name)}"><b>/${esc(m.name)}</b> <span class="ag-mut">${esc(m.hint)}</span>` +
      (m.description ? `<div class="ag-od">${esc(m.description)}</div>` : '') + '</button>').join('') ||
      '<p class="ag-mut">No commands.</p>'
  }

  let dirs
  async function newSession(w) {
    dirs ||= fetch('/_remote/dirs').then(r => r.json()).catch(() => [])
    const f = await formDialog(`<h3>New session</h3>
      <label>Directory<input name="cwd" list="ag-dirs" required autocomplete="off"></label>
      <datalist id="ag-dirs">${(await dirs).map(d => `<option value="${esc(d)}">`).join('')}</datalist>
      ${selectsHtml()}<label>First prompt<textarea name="prompt" rows="5" required></textarea></label>`,
      'Start')
    if (!f) return
    const r = await post('new', Object.fromEntries(f))
    if (r.error) return fail(r.error)
    select(w, r.id)
  }

  async function act(w, a, n) {
    if (a === 'info') return openDialog(infoHtml(w.x), 'info:' + w.x.id)
    if (a === 'cmds') return toggleCmds(w)
    const name = n.firstElementChild.lastChild.textContent
    if (!await confirmDialog(a === 'archive' ? `Archive "${name}"? It moves to ~/.claude/archive.` :
      `Restore "${name}" to ~/.claude/projects?`, a === 'archive' ? 'Archive' : 'Restore')) return
    const r = await post(a, {id: n.dataset.id})
    if (r.error) fail(r.error)
  }

  function select(w, id) {
    w.sel = id
    history.replaceState(null, '', '#' + encodeURIComponent(id))
    render(w)
  }

  function render(w) {
    if (w.usage) w.usage.innerHTML = usageHtml()
    const items = tree(w.page, w.hideDone, w.sel), rm = w.page
    let html = items.map(x => nodeHtml(x, w.sel, rm)).join('') ||
      '<p class="ag-mut">No running agents.</p>'
    if (!w.page) return w.tree.innerHTML = html
    // Archived sessions: a group at the bottom, folded unless opened
    const arch = archived()
    if (arch.length) html += `<div class="ag-grp${w.archOpen ? '' : ' fold'}">${I.chev}Archived ` +
      `${arch.length}</div>` + (w.archOpen ? arch.map(x => nodeHtml(x, w.sel, rm)).join('') : '')
    w.tree.innerHTML = html
    w.tree.classList.toggle('ag-rm', rm)
    w.add.hidden = !rm
    const x = w.x = items.find(i => i.id === w.sel) || arch.find(i => i.id === w.sel)
    if (!x) {
      w.input.hidden = true
      return w.head.innerHTML = '<p class="ag-mut">Select an agent on the left.</p>'
    }
    w.head.innerHTML = headHtml(x)
    const d = document.querySelector('dialog.ag-dlg')
    if (d?.open && d.dataset.key === 'info:' + x.id) d.innerHTML = infoHtml(x)
    let L = w.logs.get(x.id)
    if (!L || L.path !== x.path) w.logs.set(x.id, L = newLog(x))
    show(w, L)
    syncLive(L, x.id)
    input(w, x)
    pull(L)
  }

  // Remote turn state: live parts of every open log; the tree and the input
  // follow when a run starts or ends or a question opens or closes
  let runsKey = ''
  function onRuns(r) {
    runs = r
    const key = JSON.stringify(Object.entries(r).map(([k, v]) =>
      [k, v.running, v.stopping, Object.keys(v.asks || {})]))
    for (const w of widgets) if (w.page) {
      for (const [id, L] of w.logs) syncLive(L, id)
      if (key !== runsKey) render(w)
    }
    runsKey = key
  }

  const update = s => {
    state = s
    widgets.forEach(render)
  }

  addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-agents]').forEach(el => {
      const page = el.dataset.agents === 'page', w = {page, logs: new Map(), drafts: new Map()}
      if (page) {
        el.className = 'ag-page'
        el.innerHTML = '<header class="ag-usage"></header>' +
          `<nav class="ag-tree"><h1><span>Agents <button class="ag-icon" hidden title="New session">` +
          `${I.add}</button></span><label class="ag-hide"><input type="checkbox" ` +
          'id="ag-hide-done"> Hide finished</label></h1><div></div></nav>' +
          '<main class="ag-main"><div></div><div class="ag-in" hidden></div></main>'
        w.usage = el.querySelector('.ag-usage')
        // Hide finished subagents; remembered in this browser
        const hide = el.querySelector('#ag-hide-done')
        hide.checked = w.hideDone = localStorage.getItem('agents-hide-done') === '1'
        hide.onchange = () => {
          w.hideDone = hide.checked
          localStorage.setItem('agents-hide-done', w.hideDone ? '1' : '0')
          render(w)
        }
        w.archOpen = localStorage.getItem('agents-archived-open') === '1'
        w.add = el.querySelector('h1 button')
        w.add.onclick = () => newSession(w)
        w.tree = el.querySelector('.ag-tree div')
        w.main = el.querySelector('.ag-main')
        w.head = w.main.firstChild
        w.input = w.main.lastChild
        inputInit(w)
        w.main.addEventListener('click', e => {
          const a = e.target.closest('[data-act]')
          if (a) act(w, a.dataset.act)
        })
        w.sel = decodeURIComponent(location.hash.slice(1))
      } else {
        el.innerHTML = '<div class="ag-list"></div>'
        w.tree = el.firstChild
      }
      w.tree.addEventListener('click', e => {
        const a = e.target.closest('[data-act]'), n = e.target.closest('.ag-node')
        if (a) return act(w, a.dataset.act, n)
        if (e.target.closest('.ag-grp')) {
          localStorage.setItem('agents-archived-open', (w.archOpen = !w.archOpen) ? '1' : '0')
          return render(w)
        }
        if (!n) return
        if (!page) return location.href = '/_/agents.html#' + encodeURIComponent(n.dataset.id)
        select(w, n.dataset.id)
      })
      widgets.push(w)
    })
    if (!widgets.length) return
    // The page's stream, else (a doc in an app frame) the app's: the browser
    // has few connections per host.  A frame's listeners leave with it.
    let es = window.DOCS_EVENTS
    try {es ||= parent !== window && parent.DOCS_EVENTS} catch {}
    es ||= new EventSource('/_events?agents')
    const ac = new AbortController(), on = (k, f) => es.addEventListener(k, e => f(JSON.parse(e.data)), {signal: ac.signal})
    addEventListener('pagehide', () => ac.abort())
    on('agents', update)
    fetch('/_agents').then(r => r.json()).then(update)
    if (widgets.some(w => w.page)) {
      on('remote', onRuns)
      fetch('/_remote/runs').then(r => r.json()).then(onRuns)
    }
    setInterval(() => widgets.forEach(render), 10000)
  })
})()
