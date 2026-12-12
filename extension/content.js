// Isolated world: loads the page UI.  send(msg) resolves with the background's
// reply, {error} on failure; it never rejects.  onPick(f): f on the extension's
// "Add an issue" shortcut.
const send = msg => chrome.runtime.sendMessage(msg).catch(e => ({error: e.message}))
const onPick = f => chrome.runtime.onMessage.addListener(m => {if (m?.op == 'pick') f()})
import(chrome.runtime.getURL('page/ui.js')).then(m => m.start({send, onPick}))
