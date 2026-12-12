// Main world: answers jmpdsk-notes:probe at once with the Vue component chain of
// the event's target, as a JSON string {components, file}.  Reads only.
document.addEventListener('jmpdsk-notes:probe', e => {
  let el = e.target, components = [], file = null
  while (el && !el.__vueParentComponent) el = el.parentElement  // e.g. a canvas added by hand
  for (let c = el?.__vueParentComponent; c; c = c.parent) {
    const name = c.type.__name || c.type.name
    if (name) components.push(name)
    file ||= c.type.__file || null
  }
  const detail = JSON.stringify({components, file})
  document.dispatchEvent(new CustomEvent('jmpdsk-notes:component', {detail}))
}, true)
