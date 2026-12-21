// Lucide icons (src/icons/lucide, unmodified), by the names the app uses
const svg = import.meta.glob('../icons/lucide/*.svg', {query: '?raw', import: 'default', eager: true})
const L = n => svg[`../icons/lucide/${n}.svg`]

export default {
  info: L('info'), add: L('plus'), archive: L('archive'), restore: L('archive-restore'),
  cmd: L('square-slash'), x: L('x'), chev: L('chevron-down'), lock: L('lock'), unlock: L('lock-open'),
  timer: L('timer'), doc: L('file-code'), md: L('file-text'), docs: L('files'), agent: L('bot'),
  popout: L('external-link'), settings: L('settings'), artifact: L('box'), proxy: L('globe'),
  alert: L('circle-alert'), bell: L('bell'), reload: L('rotate-cw'), fork: L('git-fork'), rewind: L('undo-2'),
  issue: L('circle-dot'), comment: L('message-square'), edit: L('pencil'), issues: L('list-todo'),
  check: L('check'), search: L('search'), copy: L('copy'), trash: L('trash-2'), board: L('square-kanban'),
  done: L('circle-check'), skip: L('circle-slash'), discuss: L('messages-square'), image: L('image-plus'),
  labels: L('tag'), newProject: L('folder-plus'), editProject: L('folder-pen'), reply: L('reply'), deny: L('ban'),
  file: L('file'), fileImage: L('file-image'), folder: L('folder'), folderOpen: L('folder-open'),
  hide: L('eye-off'), show: L('eye'),
  link: L('link'), code: L('code'), login: L('log-in'), logout: L('log-out'), send: L('send'), stop: L('square'), next: L('arrow-right'),
  terminal: L('square-terminal'), zoomIn: L('zoom-in'), zoomOut: L('zoom-out'),
  map: L('map'), outline: L('list'), download: L('download'), upload: L('upload'), save: L('save'),
}
