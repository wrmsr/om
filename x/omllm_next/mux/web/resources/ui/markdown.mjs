// @ts-check


// @ts-ignore - vendored browser ESM without bundled .d.ts
import {Marked} from '../vendor/packages/marked/index.js'


////


/** @returns {string} */
function escapeHtml(/** @type {string} */ s) {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}


/** @returns {string | null} */
export function safeHref(/** @type {string | null | undefined} */ href) {
  if (!href) {
    return null
  }
  const trimmed = href.trim()
  if (/^(https?:|mailto:)/i.test(trimmed)) {
    return trimmed
  }
  return null
}


const renderer = {
  /** @returns {string} */
  html(/** @type {{text?: string, raw?: string}} */ tok) {
    return `<pre class="md-html"><code>${escapeHtml(tok.text || tok.raw || '')}</code></pre>`
  },

  /** @returns {string} */
  link(/** @type {{href?: string, text?: string}} */ tok) {
    const label = escapeHtml(tok.text || tok.href || '')
    const href = safeHref(tok.href)
    if (!href) {
      return label
    }
    return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${label}</a>`
  },

  /** @returns {string} */
  image(/** @type {{href?: string, text?: string}} */ tok) {
    const alt = escapeHtml(tok.text || 'image')
    const href = safeHref(tok.href)
    if (!href) {
      return `[${alt}]`
    }
    return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">[${alt}]</a>`
  },
}

const marked = new Marked({
  gfm: true,
  breaks: false,
  renderer,
})


/** @returns {string} */
export function renderMarkdownHtml(/** @type {string} */ source) {
  if (!source) {
    return ''
  }
  return String(marked.parse(source))
}
