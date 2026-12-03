// Model, effort and permission mode per agent module for messages from this
// browser, and each module's model list (name, version, description, supported efforts)
import {reactive, watch} from 'vue'
import {moduleOf} from './store.js'

export const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max']

const all = {}
export function prefsOf(module) {
  if (all[module]) return all[module]
  const key = k => `agents-${module}-${k}`
  const def = {model: 'default', effort: 'high', mode: moduleOf(module)?.modes[0] || ''}
  // Before modules the keys were agents-<k>
  const p = all[module] = reactive(Object.fromEntries(Object.entries(def).map(([k, v]) =>
    [k, localStorage.getItem(key(k)) || localStorage.getItem('agents-' + k) || v])))
  watch(p, () => {for (const k in p) localStorage.setItem(key(k), p[k])})
  return p
}

export const models = reactive({})  // by module
const loading = {}
export const loadModels = module => loading[module] ||= fetch('/_remote/models?module=' + module)
  .then(r => r.json()).then(l => models[module] = Array.isArray(l) ? l : []).catch(() => [])

export const modelOf = (module, v) => models[module]?.find(m => m.value === v || m.model === v)

// "Opus 5.5" from the CLI's description ("Opus 5.5 · Best for …"), else the id
export const modelLabel = (module, v) => modelOf(module, v)?.description.split(' · ')[0] || v
