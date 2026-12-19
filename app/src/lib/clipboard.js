// Copy text: the async clipboard, else (refused, as in some sandboxes) the
// old copy command on a hidden text area
import {ref} from 'vue'

export async function copyText(text) {
  try { return await navigator.clipboard.writeText(text) } catch {}
  const t = Object.assign(document.createElement('textarea'), {value: text})
  t.style.cssText = 'position: fixed; opacity: 0'
  document.body.append(t)
  t.select()
  const ok = document.execCommand('copy')
  t.remove()
  if (!ok) throw new Error('Copy refused')
}

// A copy button's state: copied is true for a moment after each copy
export function useCopy() {
  const copied = ref(false)
  let timer
  const copy = text => copyText(text).then(() => {
    copied.value = true
    clearTimeout(timer)
    timer = setTimeout(() => copied.value = false, 1500)
  })
  return {copied, copy}
}
