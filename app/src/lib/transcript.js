// A transcript as display entries: messages, tool calls with their results
import {reactive, shallowReactive} from 'vue'
import {esc, fields, linkImages, markdown, resultText, summary, toolInput} from './format.js'

// A window of a transcript's records: first to last of total, by index (the
// server's); each entry keeps rec, the index of the record that made it
export function newLog(path) {
  return {path, first: 0, last: 0, total: -1, entries: shallowReactive([]), tools: new Map()}
}

// A stable key per entry, for v-for: entries come and go at both ends
const keys = new WeakMap()
let lastKey = 0
export const keyOf = e => keys.get(e) ?? (keys.set(e, ++lastKey), lastKey)

// Records from index first: after the window's, or before them
export function addRecords(L, first, records, before = false) {
  const E = before ? {...L, entries: []} : L  // the same tools: a result loaded before its call finds none
  records.forEach((r, k) => {
    const m = E.entries.length
    addRecord(E, r)
    for (let j = m; j < E.entries.length; j++) E.entries[j].rec ??= first + k
  })
  if (before) L.entries.unshift(...E.entries)
}

// Keep only the entries of records first to last
export function keepRecords(L, first, last) {
  const l = L.entries.filter(e => first <= e.rec && e.rec < last)
  L.entries.splice(0, L.entries.length, ...l)
  for (const [id, e] of L.tools) if (!l.includes(e)) L.tools.delete(id)
  Object.assign(L, {first, last})
}

function tool(L, b) {
  const i = b.input || {}, e = reactive({k: 'tool', id: b.id, results: []})
  if (b.name === 'AskUserQuestion' && i.questions) {
    const q = i.questions[0] || {}
    Object.assign(e, {k: 'ask', input: i, label: q.header || q.question || 'questions', body: fields(i)})
  } else if (b.name === 'Bash' && i.command)
    Object.assign(e, {head: linkImages(esc(summary(b.name, i))), ...toolInput(b.name, i)})
  else Object.assign(e, {head: linkImages(esc(summary(b.name, i)), i.file_path), body: fields(i)})
  L.tools.set(b.id, e)
  L.entries.push(e)
}

// A note: what went into the session besides the user's own words, folded
// to one line (label): a scheduled prompt, another session's message, a
// task's notification, the summary of a compaction, the model's thinking
const note = (L, cls, label, body) => L.entries.push({k: 'note', cls, label, html: markdown(body.trim())})
const tagged = (t, tag) => t.match(new RegExp(`<${tag}>([\\s\\S]*?)</${tag}>`))?.[1].trim()

// Context: the system prompt, tools and what Claude Code adds to a turn, one
// folded line per run of them, each part folded inside
function context(L, parts) {
  let e = L.entries.at(-1)
  if (e?.cls !== 'context') L.entries.push(e = reactive({k: 'note', cls: 'context', parts: []}))
  e.parts.push(...parts)
  e.label = 'Context: ' + [...new Set(e.parts.map(p => p[0].replace(/ \(\d+\)$/, '')))].join(', ')
  e.html = e.parts.map(([name, text]) => `<details><summary>${esc(name)}</summary><pre>${esc(text)}</pre></details>`).join('')
}

export function addRecord(L, r) {
  if (r.type === 'context') return context(L, r.parts)
  const c = r.message?.content
  const msg = (cls, text) => {
    if (!text.trim()) return
    if (r.compact) return note(L, 'compact', 'Conversation compacted', text)
    if (text.startsWith('<task-notification>'))
      return note(L, 'task', tagged(text, 'summary') || 'Task notification', tagged(text, 'result') || '')
    const peer = text.match(/<cross-session-message\b([^>]*)>([\s\S]*?)<\/cross-session-message>/)
    if (peer) return note(L, 'peer', `Message from ${peer[1].match(/from-name="([^"]*)"/)?.[1] || 'another session'}`, peer[2])
    if (r.meta) return text.startsWith('<') || note(L, 'meta', text.trim().split('\n')[0].slice(0, 120), text)
    // A slash command the user ran, and its output
    const cmd = text.match(/<command-name>([^<]*)<\/command-name>/)
    const out = text.match(/<local-command-stdout>([\s\S]*?)<\/local-command-stdout>/)
    // Output arrives as its own record: fold it into the command just before
    const last = L.entries.at(-1)
    if (cls === 'user' && out && !cmd && last?.cmd && !last.out) {
      last.out = markdown(out[1].trim())
      return
    }
    if (cls === 'user' && (cmd || out)) return L.entries.push(reactive({k: 'msg', cls, cmd: !!cmd,
      text: cmd ? [cmd[1], text.match(/<command-args>([^<]*)</)?.[1]].filter(Boolean).join(' ') : '',
      out: out && markdown(out[1].trim())}))  // e.g. /context prints markdown
    if (cls === 'user' && text.startsWith('<')) return
    L.entries.push(cls === 'assistant' ? {k: 'msg', cls, html: markdown(text)} : {k: 'msg', cls, text, uuid: r.uuid})
  }
  if (typeof c === 'string') return msg(r.type, c)
  for (const b of c || []) {
    if (b.type === 'text') msg(r.type, b.text)
    else if (b.type === 'thinking' && b.thinking?.trim()) note(L, 'thinking', 'Thinking', b.thinking)
    else if (b.type === 'tool_use') tool(L, b)
    else if (b.type === 'tool_result') {
      const e = L.tools.get(b.tool_use_id)
      if (!e) continue
      if (e.k === 'ask') e.ask = r.ask || {answers: {}}
      e.results.push({text: resultText(b.content), err: b.is_error})
    }
  }
}
