// Service worker: the page UI's calls to jmpdsk, screenshots, and the content
// scripts on the listed sites
import {load} from './config.js'

async function api(method, path, body, type = 'application/json') {
  const {url, token} = await load()
  const headers = {Authorization: 'Bearer ' + token}
  if (body) headers['Content-Type'] = type
  if (body && type == 'application/json') body = JSON.stringify(body)
  const r = await fetch(url.replace(/\/$/, '') + '/_issues' + path, {method, headers, body})
  const data = await r.json().catch(() => ({error: `${r.status} ${r.statusText}, not JSON`}))
  if (!r.ok || data.error) throw new Error(data.error || `${r.status} ${r.statusText}`)
  return data
}

const MAX_SHOT = 1600  // px, the long side: small enough for an agent to read

// The tab's visible viewport, cropped to rect (CSS pixels), clamped to the image and
// scaled down to MAX_SHOT
async function shot(tab, [x, y, w, h], dpr) {
  if (!(await chrome.tabs.get(tab.id)).active) throw new Error('tab not visible')
  const url = await chrome.tabs.captureVisibleTab(tab.windowId, {format: 'png'})
  const img = await createImageBitmap(await (await fetch(url)).blob())
  const clamp = (v, max) => Math.min(Math.max(Math.round(v * dpr), 0), max)
  const x0 = clamp(x, img.width), y0 = clamp(y, img.height)
  const cw = clamp(x + w, img.width) - x0, ch = clamp(y + h, img.height) - y0
  if (cw <= 0 || ch <= 0) throw new Error('rect not in view')
  const k = Math.min(1, MAX_SHOT / Math.max(cw, ch))
  const canvas = new OffscreenCanvas(Math.round(cw * k), Math.round(ch * k))
  canvas.getContext('2d').drawImage(img, x0, y0, cw, ch, 0, 0, canvas.width, canvas.height)
  return canvas.convertToBlob({type: 'image/png'})
}

// The site's repo and its subprojects, parents first
async function projects(site) {
  const {projects} = await api('GET', '/projects')
  const repo = projects.find(p => !p.parent && p.sites?.includes(site))?.key
  return {projects: projects.filter(p => p.repo === repo)}
}

// site is the tab's host; get, patch, comment and shot go by the issue's ref.  A new
// issue goes to its project in the site's repo, else to the repo.
const ops = {
  list: site => api('GET', '?' + new URLSearchParams({site, state: 'open'})),
  labels: site => api('GET', '/labels?' + new URLSearchParams({site})),
  projects,
  get: (site, {ref}) => api('GET', '/' + ref),
  new: (site, {issue}) => api('POST', '', {issue: {...issue, site}}),
  patch: (site, {ref, fields}) => api('PATCH', '/' + ref, fields),
  comment: (site, {ref, text}) => api('POST', `/${ref}/comments`, {text}),
  shot: async (site, {ref, name, rect, dpr}, tab) =>
    api('PUT', `/${ref}/shots/${name}.png`, await shot(tab, rect, dpr), 'image/png'),
}

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  const op = ops[msg?.op]
  if (!op || !sender.tab) return reply({error: 'unknown op ' + msg?.op})
  op(new URL(sender.tab.url).host, msg, sender.tab).then(reply, e => reply({error: e.message}))
  return true
})

// The "Add an issue" shortcut: the tab's UI starts picking; no UI there, nothing
chrome.commands.onCommand.addListener((cmd, tab) =>
  cmd == 'pick' && chrome.tabs.sendMessage(tab.id, {op: 'pick'}).catch(() => {}))

// Content scripts: the UI in the isolated world, the probe in the main world.
// Match patterns with a port need a scheme, not *.
const patterns = site => [`http://${site}/*`, `https://${site}/*`]
async function register() {
  const {sites} = await load()
  await chrome.scripting.unregisterContentScripts()
  if (!sites.length) return
  const matches = sites.flatMap(patterns), runAt = 'document_idle'
  await chrome.scripting.registerContentScripts([
    {id: 'content', js: ['content.js'], matches, runAt},
    {id: 'probe', js: ['probe.js'], matches, runAt, world: 'MAIN'}])
}

chrome.runtime.onInstalled.addListener(register)
chrome.storage.onChanged.addListener(c => c.sites && register())
