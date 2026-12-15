// @ts-check


import {el} from './dom.mjs'


////


/**
 * @typedef {import('../core/store.mjs').MuxStore} MuxStore
 * @typedef {import('../core/store.mjs').SessionRecord} SessionRecord
 */


/** @returns {void} */
export function renderSidebar(
  /** @type {HTMLElement} */ container,
  /** @type {MuxStore} */ store,
  /** @type {(sessionId: string) => void} */ onSelect,
) {
  container.textContent = ''
  const records = store.filteredSessions()

  if (records.length === 0) {
    container.appendChild(el(
      'div',
      {className: 'item-notice'},
      store.sessions.size === 0 ? 'No sessions running yet.' : 'No sessions match this filter.',
    ))
    return
  }

  for (let i = 0; i < records.length; i += 1) {
    const rec = records[i]
    const s = rec.summary
    const isSelected = s.session_id === store.selectedId
    const perms = s.pending_permissions || []
    const needsAttention = perms.length > 0 || s.state === 'error'

    const cls = [
      'session-card',
      isSelected ? 'selected' : '',
      needsAttention ? 'needs-attention' : '',
    ].filter(Boolean).join(' ')

    const harnessCls = `badge badge-${s.spec.harness}`
    /** @type {HTMLElement[]} */ const badges = [
      el('span', {className: harnessCls}, s.spec.harness),
      el('span', {className: 'badge'}, s.spec.driver_kind),
    ]

    if (s.spec.target && s.spec.target.type === 'docker') {
      badges.push(el('span', {className: 'badge badge-docker'}, `docker:${s.spec.target.container || ''}`))
    }

    if (perms.length > 0) {
      badges.push(el('span', {className: 'badge badge-amber'}, `${perms.length} approval`))
    } else if (s.state === 'error') {
      badges.push(el('span', {className: 'badge badge-red'}, 'error'))
    }

    const rowTop = el(
      'div',
      {className: 'session-card-row'},
      el('span', {className: 'status-dot', dataset: {state: s.state}}),
      el('span', {className: 'session-card-name', title: s.name}, s.name),
      rec.unread > 0 ? el('span', {className: 'unread-badge'}, String(rec.unread)) : null,
      i < 9 ? el('span', {className: 'shortcut-hint'}, String(i + 1)) : null,
    )

    const card = el(
      'button',
      {
        type: 'button',
        className: cls,
        role: 'option',
        'aria-selected': isSelected ? 'true' : 'false',
        dataset: {sessionId: s.session_id},
        onClick: () => {
          onSelect(s.session_id)
        },
      },
      rowTop,
      el('div', {className: 'session-card-meta'}, ...badges),
      el('div', {className: 'session-card-cwd', title: s.spec.cwd}, s.spec.cwd),
    )

    container.appendChild(card)
  }
}
