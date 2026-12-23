// In every page jmpdsk serves, first (jmpdsk/pages.py).  The page is sandboxed:
// it and the app (DocView.vue) can only send each other messages.
//   to the app: {jmpdsk: 'link', url}, 'blocked' {site}, 'zoom' {d}
//   from the app: 'changed' {paths} of files, 'reload'
(() => {
  const tell = (jmpdsk, d) => parent.parent.postMessage({jmpdsk, ...d}, '*')  // past the app's frame around it
  const KEY = /^\/_p\/(\d+)-\w+/
  const path = u => decodeURIComponent(u.search === '?progress' ? '/_/progress.json' : u.pathname.replace(KEY, ''))

  // A reload keeps the scroll position in the window's name: there is no storage
  const reload = () => {name = 'y' + scrollY; location.reload()}
  if (/^y\d/.test(name)) {
    const y = +name.slice(1)
    name = ''
    addEventListener('load', () => scrollTo(0, y))
  }
  addEventListener('message', e => {
    if (e.source !== parent.parent) return
    if (e.data.jmpdsk === 'reload') reload()
    if (e.data.jmpdsk !== 'changed') return
    const used = new Set([location, ...performance.getEntriesByType('resource').map(r => new URL(r.name))].map(path))
    if (e.data.paths.some(p => used.has(p))) reload()
  })

  // Without an origin the page's own images and videos count as another site's:
  // a canvas they are drawn on can't be read.  Asked for by CORS, they can.
  const own = location.origin + location.pathname.match(KEY)[0] + '/', srcs = 'img[src], video[src]'
  const cors = (el, src) => {
    if (el.crossOrigin === null && URL.parse?.(src, document.baseURI)?.href.startsWith(own)) el.crossOrigin = 'anonymous'
  }
  for (const {prototype} of [HTMLImageElement, HTMLMediaElement]) {
    const d = Object.getOwnPropertyDescriptor(prototype, 'src')
    Object.defineProperty(prototype, 'src', {...d, set(v) {cors(this, v); d.set.call(this, v)}})
  }
  new MutationObserver(l => l.forEach(({target, addedNodes}) => [target, ...addedNodes].forEach(n => {
    if (n.matches?.(srcs)) cors(n, n.getAttribute('src'))
    if (n !== target) n.querySelectorAll?.(srcs).forEach(e => cors(e, e.getAttribute('src')))
  }))).observe(document, {childList: true, subtree: true, attributeFilter: ['src']})

  document.addEventListener('securitypolicyviolation', e => {
    const u = URL.parse?.(e.blockedURI)
    if (u && /^https?:$/.test(u.protocol) && u.host !== location.host) tell('blocked', {site: u.origin})
  })

  // The page's own pages load here; the app opens other links
  addEventListener('click', e => {
    const a = e.composedPath().find(x => x.localName === 'a' && x.href)
    if (!a || e.defaultPrevented) return
    const u = new URL(a.href), [key, n] = location.pathname.match(KEY)
    if (u.origin === location.origin && u.pathname.startsWith(key)) {
      if (u.pathname === location.pathname && u.hash) return
      const scope = location.pathname.split('/').slice(0, +n + 3).join('/')
      if (u.pathname.startsWith(scope) && /(\/|\.html?)$/.test(u.pathname) && !a.target && !e.ctrlKey && !e.metaKey) return
      u.pathname = u.pathname.replace(KEY, '')
    }
    if (!/^(https?|mailto):$/.test(u.protocol)) return
    e.preventDefault()
    tell('link', {url: u.href})
  })

  // The zoom keys and wheel are the tab's (app/src/lib/zoom.js)
  const zoom = (e, d) => {e.preventDefault(); tell('zoom', {d})}
  addEventListener('keydown', e => {
    const d = {'=': 1, '+': 1, '-': -1, '_': -1, '0': 0}[e.key]
    if ((e.ctrlKey || e.metaKey) && !e.altKey && d !== undefined) zoom(e, d)
  })
  addEventListener('wheel', e => e.ctrlKey && e.deltaY && zoom(e, -Math.sign(e.deltaY)), {passive: false})
})()
