// Settings, shared by the options page and the background.  Defaults from
// defaults.json beside this file, if any (the sbx template writes one)
const defaults = () => fetch(chrome.runtime.getURL('defaults.json')).then(r => r.json()).catch(() => ({}))
export const load = async () =>
  chrome.storage.local.get({url: 'https://localhost:8253', token: '', sites: [], ...await defaults()})
