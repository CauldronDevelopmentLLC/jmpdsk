import {createApp} from 'vue'
import App from './App.vue'
import Solo from './Solo.vue'
import {openItem} from './lib/layout.js'
import './style.css'

// /#view=<item>: that item alone in this browser tab.  /#open=<item>: the
// whole app with the item opened (e.g. #open=file:jmpdsk/README.md#L10).
const hash = (k) => location.hash.match(new RegExp(`^#${k}=(.+)`))?.[1]
const view = hash('view'), open = hash('open')
if (view) createApp(Solo, {item: decodeURIComponent(view)}).mount('#app')
else {
  createApp(App).mount('#app')
  if (open) {
    openItem(decodeURIComponent(open))
    history.replaceState(null, '', location.pathname)
  }
}
