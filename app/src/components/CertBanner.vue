<!-- The browser let the page through its certificate warning but fails the
     app's requests: how to trust the certificate -->
<script setup>
import {ref} from 'vue'
import {untrusted} from '../lib/store.js'
import Icon from './Icon.vue'

const url = (navigator.brave ? 'brave' : 'chrome') + '://certificate-manager/localcerts/usercerts'
const copied = ref(false)
const copy = () => navigator.clipboard.writeText(url)
  .then(() => {copied.value = true; setTimeout(() => copied.value = false, 1500)})
const reload = () => location.reload()
</script>

<template>
  <div v-if="untrusted" class="ag-banner cert" role="alert">
    <p><Icon n="alert"/><b>The browser does not trust this server's certificate</b>, so the app
      cannot reach the server.</p>
    <ol>
      <li><a href="/_cert" download>Download the certificate</a>.</li>
      <li>Paste <code class="ag-mono">{{ url }}</code><button class="ag-icon" :title="copied ? 'Copied' : 'Copy'"
        @click="copy"><Icon :n="copied ? 'check' : 'copy'"/></button> in the address bar (pages
        cannot link there) and import the file under Trusted Certificates.</li>
      <li><a href="" @click.prevent="reload">Reload this page</a>.</li>
    </ol>
  </div>
</template>

<style scoped>
.cert { flex-direction: column; align-items: flex-start; gap: 2px; white-space: normal; }
p, ol { margin: 0; }
ol { padding-left: 2.6rem; }
p .ic { vertical-align: -3px; margin-right: 6px; }
a, .ag-icon { color: inherit; }
.ag-icon { vertical-align: middle; }
code { padding: 1px 4px; border-radius: 3px; background: color-mix(in srgb, currentColor 15%, transparent); }
</style>
