// Settings, shared by the options page and the background
export const load = () => chrome.storage.local.get({url: 'https://localhost:8253', token: '', sites: []})
