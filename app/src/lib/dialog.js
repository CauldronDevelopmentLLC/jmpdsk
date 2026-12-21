// One modal dialog at a time: a component, its props and a promise for its result
import {markRaw, shallowRef} from 'vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'

export const dialog = shallowRef(null)

export function openDialog(is, props = {}) {
  return new Promise(resolve => {
    dialog.value?.resolve()
    dialog.value = {is: markRaw(is), props, resolve}
  })
}

export function closeDialog(v) {
  const d = dialog.value
  dialog.value = null
  d?.resolve(v)
}

export const confirm = (text, ok) => openDialog(ConfirmDialog, {text, ok})
// Unsaved changes: true to save, 'Discard', or undefined to resume
export const unsavedAsk = () => openDialog(ConfirmDialog,
  {text: 'You have unsaved changes.', ok: 'Save', cancel: 'Resume', cancelIcon: 'edit', choices: [['Discard', 'trash']]})
export const fail = text => openDialog(ConfirmDialog, {text, ok: 'OK', error: true})
export const tell = text => openDialog(ConfirmDialog, {text, ok: 'OK', info: true})
// A line of text, starting as value; falsy when cancelled or blank
export const ask = (text, value, ok) => openDialog(ConfirmDialog, {text, value, ok})
