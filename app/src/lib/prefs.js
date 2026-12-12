// Model, effort and permission mode per agent: this browser's defaults
// for new sessions; a session's own (settings) once it has them.  Each agent's model list (name, version, description, supported
// efforts) and the names of accounts
import {reactive, watch} from 'vue'
import {can, agentOf} from './store.js'

export const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max']

const all = {}
export function prefsOf(agent) {
  if (all[agent]) return all[agent]
  const key = k => `agents-${agent}-${k}`
  const def = {model: 'default', effort: 'high', mode: agentOf(agent)?.modes[0] || ''}
  // Once the keys were agents-<k>
  const p = all[agent] = reactive(Object.fromEntries(Object.entries(def).map(([k, v]) =>
    [k, localStorage.getItem(key(k)) || localStorage.getItem('agents-' + k) || v])))
  watch(p, () => {for (const k in p) localStorage.setItem(key(k), p[k])})
  return p
}

// A session's model, effort and mode: its own, else what its first message from here brings
export const optsOf = x => x.settings || prefsOf(x.agent)

export const models = reactive({})  // by agent
const loading = {}
export const loadModels = agent => loading[agent] ||= fetch('/_remote/models?agent=' + agent)
  .then(r => r.json()).then(l => models[agent] = Array.isArray(l) ? l : []).catch(() => [])

export const modelOf = (agent, v) => models[agent]?.find(m => m.value === v || m.model === v)

// "Opus 5.5" from the CLI's description ("Opus 5.5 · Best for …"), else the id
export const modelLabel = (agent, v) => modelOf(agent, v)?.description.split(' · ')[0] || v

// The account a session runs on (an agent's "accounts"), by name
export const ACCOUNTS = {subscription: 'Subscription', api: 'API key', openrouter: 'OpenRouter'}
export const accountLabel = a => ACCOUNTS[a] || a
// A session's account, else the one its next turn takes; '' when its agent has none
export const accountOf = x => can(x.agent, 'account') && (x.account || agentOf(x.agent).account) || ''
