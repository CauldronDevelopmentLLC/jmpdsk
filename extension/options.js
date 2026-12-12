// Options: jmpdsk URL, token and sites.  Save asks for <all_urls>, which
// captureVisibleTab needs; the scripts still run on the listed sites only.
import {load} from './config.js'

const $ = id => document.getElementById(id)
const status = s => $('status').textContent = s

load().then(c => {
  $('url').value = c.url
  $('token').value = c.token
  $('sites').value = c.sites.join('\n')
})

$('save').onclick = async () => {
  const url = $('url').value.trim(), token = $('token').value.trim()
  const sites = [...new Set($('sites').value.split(/\s+/).filter(s => s))]
  // Before any await: request() needs the click's user gesture
  const granted = chrome.permissions.request({origins: ['<all_urls>']})
  await chrome.storage.local.set({url, token, sites})
  status(await granted ? 'Saved.' : 'Saved, but without access to the sites.')
}
