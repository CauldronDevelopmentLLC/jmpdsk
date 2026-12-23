// File viewers by extension (FileView.vue): a file shows in the first whose ext
// has its own, else as text (CodeView.vue).  A viewer gets the file's url
// (/<repo>/<path>).  rendered: the file is a page,
// with a Source toggle to show its text.  bare: no bar above it alone in a
// browser tab.  Adding a type: one entry.
import DocView from '../components/DocView.vue'
import ImageView from '../components/ImageView.vue'
import BinaryView from '../components/BinaryView.vue'

export const viewers = [
  {ext: ['md'], view: DocView, icon: 'md', rendered: true},
  {ext: ['html', 'htm'], view: DocView, icon: 'doc', rendered: true, bare: true},
  {ext: ['png', 'jpg', 'jpeg', 'gif', 'webp', 'avif', 'svg', 'ico', 'bmp'], view: ImageView, icon: 'fileImage'},
  {ext: ['pdf', 'zip', 'gz', 'tgz', 'xz', 'bz2', 'zst', '7z', 'jar', 'whl', 'woff', 'woff2', 'ttf', 'otf',
    'mp3', 'mp4', 'webm', 'ogg', 'wav', 'o', 'a', 'so', 'dll', 'exe', 'pyc', 'class', 'db', 'sqlite'],
    view: BinaryView, icon: 'file'},
]
const text = {icon: 'file'}  // CodeView

export const viewerOf = path => {
  const e = path.includes('.') ? path.split('.').pop().toLowerCase() : ''
  return viewers.find(v => v.ext.includes(e)) || text
}
