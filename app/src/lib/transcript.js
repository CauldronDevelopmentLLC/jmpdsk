// A transcript as display entries: messages, tool calls with their results
import {reactive, shallowReactive} from 'vue'
import {esc, fields, linkImages, markdown, resultText, shell, summary} from './format.js'

export function newLog(path) {
  return {path, offset: -1, entries: shallowReactive([]), tools: new Map()}
}

function tool(L, b) {
  const i = b.input || {}, e = reactive({k: 'tool', id: b.id, results: []})
  if (b.name === 'AskUserQuestion' && i.questions) {
    const q = i.questions[0] || {}
    Object.assign(e, {k: 'ask', input: i, label: q.header || q.question || 'questions', body: fields(i)})
  } else if (b.name === 'Bash' && i.command) {
    const {command, description, ...rest} = i
    Object.assign(e, {head: linkImages(esc(summary(b.name, i))), sh: shell(command),
      body: Object.keys(rest).length ? fields(rest) : ''})
  } else Object.assign(e, {head: linkImages(esc(summary(b.name, i)), i.file_path), body: fields(i)})
  L.tools.set(b.id, e)
  L.entries.push(e)
}

export function addRecord(L, r) {
  const c = r.message?.content
  const msg = (cls, text) => {
    if (!text.trim()) return
    // A slash command the user ran, and its output
    const cmd = text.match(/<command-name>([^<]*)<\/command-name>/)
    const out = text.match(/<local-command-stdout>([\s\S]*?)<\/local-command-stdout>/)
    if (cls === 'user' && (cmd || out)) return L.entries.push({k: 'msg', cls,
      text: cmd ? [cmd[1], text.match(/<command-args>([^<]*)</)?.[1]].filter(Boolean).join(' ') : '', out: out?.[1].trim()})
    if (cls === 'user' && text.startsWith('<')) return
    L.entries.push(cls === 'assistant' ? {k: 'msg', cls, html: markdown(text)} : {k: 'msg', cls, text})
  }
  if (typeof c === 'string') return msg(r.type, c)
  for (const b of c || []) {
    if (b.type === 'text') msg(r.type, b.text)
    else if (b.type === 'tool_use') tool(L, b)
    else if (b.type === 'tool_result') {
      const e = L.tools.get(b.tool_use_id)
      if (!e) continue
      if (e.k === 'ask') e.ask = r.ask || {answers: {}}
      e.results.push({text: resultText(b.content), err: b.is_error})
    }
  }
}
