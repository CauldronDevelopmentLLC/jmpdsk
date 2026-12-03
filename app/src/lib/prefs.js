// Model, effort and permission mode for messages from this browser, and the
// CLI's model list (name, version, description, supported efforts)
import {reactive, ref, watch} from 'vue'

export const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max']
export const MODES = ['bypassPermissions', 'acceptEdits', 'default', 'plan', 'dontAsk']
const DEF = {model: 'default', effort: 'high', mode: 'bypassPermissions'}

export const prefs = reactive(Object.fromEntries(Object.entries(DEF).map(([k, v]) =>
  [k, localStorage.getItem('agents-' + k) || v])))
watch(prefs, () => {for (const k in prefs) localStorage.setItem('agents-' + k, prefs[k])})

export const models = ref([])
let loading
export const loadModels = () => loading ||= fetch('/_remote/models').then(r => r.json())
  .then(l => models.value = Array.isArray(l) ? l : []).catch(() => [])

export const modelOf = v => models.value.find(m => m.value === v || m.model === v)

// "Opus 5.5" from the CLI's description ("Opus 5.5 · Best for …"), else the id
export const modelLabel = v => modelOf(v)?.description.split(' · ')[0] || v
