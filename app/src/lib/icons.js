// Lucide icons (src/icons/lucide, unmodified), by the names the app uses
const svg = import.meta.glob('../icons/lucide/*.svg', {query: '?raw', import: 'default', eager: true})
const L = n => svg[`../icons/lucide/${n}.svg`]

export default {
  info: L('info'), add: L('plus'), archive: L('archive'), restore: L('archive-restore'),
  cmd: L('square-slash'), x: L('x'), chev: L('chevron-down'), lock: L('lock'), unlock: L('lock-open'),
  timer: L('timer'), doc: L('file-code'), md: L('file-text'), docs: L('files'), agent: L('bot'),
  popout: L('external-link'), settings: L('settings'), artifact: L('box'), proxy: L('globe'),
  alert: L('circle-alert'), bell: L('bell'), reload: L('rotate-cw'),
}
