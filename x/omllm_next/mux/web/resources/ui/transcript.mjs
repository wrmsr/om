// @ts-check


import {
  el,
  renderSimpleDiff,
} from './dom.mjs'

import {renderMarkdownHtml} from './markdown.mjs'


////


/**
 * @typedef {import('../core/api.mjs').TranscriptItem} TranscriptItem
 * @typedef {import('../core/store.mjs').MuxStore} MuxStore
 *
 * @typedef {{
 *   onPermission: (sessionId: string, permId: string, optionId: string | null, allow: boolean) => void,
 *   onQuickLaunch: (presetName: string) => void,
 *   onOpenNewModal: () => void,
 * }} TranscriptCallbacks
 */


/** @returns {string} */
function toolStatusGlyph(/** @type {string} */ status) {
  if (status === 'completed') {
    return '\u2713'
  }
  if (status === 'failed') {
    return '\u2717'
  }
  if (status === 'cancelled') {
    return '-'
  }
  return '\u25cc'
}


/** @returns {HTMLElement} */
function renderItem(
  /** @type {string} */ sessionId,
  /** @type {TranscriptItem} */ item,
  /** @type {TranscriptCallbacks} */ cbs,
) {
  if (item.kind === 'user') {
    return el(
      'article',
      {className: 'item item-user', dataset: {itemId: item.item_id}},
      el(
        'div',
        {className: 'item-head'},
        el('strong', null, 'you'),
        item.source ? el('span', {className: 'badge badge-source'}, item.source) : null,
      ),
      el('div', {className: 'item-user-text'}, item.text || ''),
    )
  }

  if (item.kind === 'assistant') {
    const mdEl = el('div', {className: 'md-body'})
    mdEl.innerHTML = renderMarkdownHtml(item.text || '')
    return el(
      'article',
      {
        className: item.streaming ? 'item item-assistant streaming' : 'item item-assistant',
        dataset: {itemId: item.item_id},
      },
      mdEl,
    )
  }

  if (item.kind === 'thought') {
    const det = el('details', {className: 'item item-thought', dataset: {itemId: item.item_id}})
    det.appendChild(el('summary', null, item.streaming ? 'Thinking...' : 'Thought'))
    det.appendChild(el('pre', null, item.text || ''))
    return det
  }

  if (item.kind === 'tool' && item.tool) {
    const t = item.tool
    const hasDiff = Boolean(t.diffs && t.diffs.length > 0)
    const det = el('details', {
      className: 'item item-tool',
      open: hasDiff || t.status === 'failed',
      dataset: {itemId: item.item_id},
    })

    const summary = el(
      'summary',
      {className: 'tool-summary'},
      el('span', {className: 'tool-status-icon', dataset: {status: t.status}}, toolStatusGlyph(t.status)),
      el('span', {className: 'badge'}, t.kind || t.name),
      el('span', {className: 'tool-title'}, t.title || t.name),
      el('span', {className: 'badge'}, t.status),
    )
    det.appendChild(summary)

    const body = el('div', {className: 'tool-body'})
    if (t.raw_input) {
      body.appendChild(el('div', {className: 'tool-section-label'}, 'Input'))
      body.appendChild(el('pre', {className: 'code-block'}, t.raw_input))
    }
    if (t.diffs && t.diffs.length > 0) {
      for (const diff of t.diffs) {
        body.appendChild(renderSimpleDiff(diff))
      }
    }
    if (t.raw_output) {
      body.appendChild(el('div', {className: 'tool-section-label'}, 'Output'))
      body.appendChild(el('pre', {className: 'code-block'}, t.raw_output))
    }
    det.appendChild(body)
    return det
  }

  if (item.kind === 'permission' && item.permission) {
    const req = item.permission
    if (item.permission_resolved) {
      return el(
        'div',
        {className: 'item item-permission resolved', dataset: {itemId: item.item_id}},
        `Approval "${req.title}" -> ${item.permission_resolved}`,
      )
    }

    const actions = el('div', {className: 'perm-actions'})
    const opts = req.options && req.options.length > 0 ? req.options : [
      {option_id: 'allow', label: 'Allow', kind: 'allow_once'},
      {option_id: 'deny', label: 'Deny', kind: 'reject_once'},
    ]
    for (const opt of opts) {
      const isDeny = opt.kind === 'reject_once' || opt.kind === 'reject_always'
      const cls = isDeny ? 'btn btn-danger' : 'btn btn-primary'
      actions.appendChild(el(
        'button',
        {
          type: 'button',
          className: cls,
          onClick: () => {
            cbs.onPermission(sessionId, req.permission_id, opt.option_id, !isDeny)
          },
        },
        opt.label,
      ))
    }

    return el(
      'section',
      {className: 'item item-permission', dataset: {itemId: item.item_id, permissionId: req.permission_id}},
      el('div', {className: 'item-head'}, el('span', {className: 'badge badge-amber'}, 'Approval Required')),
      el('strong', null, req.title),
      req.preview ? el('pre', {className: 'code-block'}, req.preview) : null,
      actions,
    )
  }

  return el(
    'div',
    {className: 'item item-notice', dataset: {itemId: item.item_id, level: item.level || 'info'}},
    item.text || '',
  )
}


/** @returns {void} */
export function renderTranscript(
  /** @type {HTMLElement} */ paneEl,
  /** @type {HTMLElement} */ listEl,
  /** @type {MuxStore} */ store,
  /** @type {TranscriptCallbacks} */ cbs,
) {
  const wasNearBottom = (paneEl.scrollHeight - paneEl.scrollTop - paneEl.clientHeight) < 60

  listEl.textContent = ''
  const rec = store.selectedRecord()

  if (!rec) {
    const tiles = el('div', {className: 'preset-grid'})
    for (const preset of store.presets.slice(0, 8)) {
      tiles.appendChild(el(
        'button',
        {
          type: 'button',
          className: 'preset-tile',
          onClick: () => {
            cbs.onQuickLaunch(preset.name)
          },
        },
        el('strong', null, preset.title),
        el('div', {className: 'session-card-meta'},
          el('span', {className: `badge badge-${preset.harness}`}, preset.harness),
          el('span', {className: 'badge'}, preset.driver_kind),
        ),
        el('span', {className: 'session-card-cwd'}, preset.description),
      ))
    }

    listEl.appendChild(el(
      'div',
      {className: 'empty-dashboard'},
      el(
        'div',
        {className: 'empty-hero'},
        el('h2', null, 'omllm.mux - Coding Harness Multiplexer'),
        el(
          'p',
          null,
          'Drive multiple Claude Code, Codex CLI, ACP, tmux, and blackbox TUI harnesses simultaneously ' +
          'across local workspaces and Docker containers.',
        ),
      ),
      tiles,
      el(
        'div',
        null,
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-primary',
            onClick: () => {
              cbs.onOpenNewModal()
            },
          },
          '+ Configure Custom / Docker Session',
        ),
      ),
    ))
    return
  }

  if (rec.items.length === 0) {
    listEl.appendChild(el(
      'div',
      {className: 'item-notice'},
      `Session "${rec.summary.name}" is ${rec.summary.state}. Send a prompt below to get started.`,
    ))
  } else {
    for (const item of rec.items) {
      listEl.appendChild(renderItem(rec.summary.session_id, item, cbs))
    }
  }

  if (wasNearBottom) {
    paneEl.scrollTop = paneEl.scrollHeight
  }
}
