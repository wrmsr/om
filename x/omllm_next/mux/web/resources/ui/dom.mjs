// @ts-check


////


/** @returns {HTMLElement} */
export function el(
  /** @type {string} */ tag,
  /** @type {Record<string, any> | null} */ attrs = null,
  /** @type {Array<Node | string | null | undefined>} */ ...children
) {
  const node = document.createElement(tag)
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) {
        continue
      }
      if (k === 'className') {
        node.className = String(v)
      } else if (k.startsWith('on') && typeof v === 'function') {
        node.addEventListener(k.slice(2).toLowerCase(), v)
      } else if (k === 'dataset' && typeof v === 'object') {
        for (const [dk, dv] of Object.entries(v)) {
          if (dv !== null && dv !== undefined) {
            node.dataset[dk] = String(dv)
          }
        }
      } else if (v === true) {
        node.setAttribute(k, '')
      } else {
        node.setAttribute(k, String(v))
      }
    }
  }
  for (const child of children) {
    if (child === null || child === undefined) {
      continue
    }
    if (typeof child === 'string') {
      node.appendChild(document.createTextNode(child))
    } else {
      node.appendChild(child)
    }
  }
  return node
}


/** @returns {HTMLElement} */
export function renderSimpleDiff(/** @type {import('../core/api.mjs').ToolDiff} */ diff) {
  const linesWrap = el('div', {className: 'diff-lines'})
  const oldLines = diff.old_text ? diff.old_text.split('\n') : []
  const newLines = diff.new_text ? diff.new_text.split('\n') : []
  if (oldLines.length > 0 && oldLines[oldLines.length - 1] === '') {
    oldLines.pop()
  }
  if (newLines.length > 0 && newLines[newLines.length - 1] === '') {
    newLines.pop()
  }

  for (const ln of oldLines) {
    linesWrap.appendChild(el('div', {className: 'diff-line del'}, `- ${ln}`))
  }
  for (const ln of newLines) {
    linesWrap.appendChild(el('div', {className: 'diff-line add'}, `+ ${ln}`))
  }

  return el(
    'div',
    {className: 'diff-block'},
    el('div', {className: 'diff-path'}, diff.path),
    linesWrap,
  )
}


/** @returns {string} */
export function formatTokens(/** @type {number} */ n) {
  if (n >= 1000000) {
    return `${(n / 1000000).toFixed(1)}M`
  }
  if (n >= 1000) {
    return `${(n / 1000).toFixed(1)}k`
  }
  return String(n)
}
