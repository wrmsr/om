// @ts-check


import {
  el,
  formatTokens,
} from './dom.mjs'


////


/**
 * @typedef {import('../core/store.mjs').MuxStore} MuxStore
 *
 * @typedef {{
 *   onViewChange: (mode: 'chat' | 'split' | 'terminal') => void,
 *   onCancel: (sessionId: string) => void,
 *   onStop: (sessionId: string) => void,
 *   onStart: (sessionId: string) => void,
 *   onRemove: (sessionId: string) => void,
 *   onCopyAttach: (cmd: string) => void,
 *   onJumpSession: (sessionId: string) => void,
 *   onQuickApprove: (sessionId: string, permissionId: string, allow: boolean) => void,
 * }} HeaderCallbacks
 */


/** @returns {void} */
export function renderAttentionStrip(
  /** @type {HTMLElement} */ container,
  /** @type {MuxStore} */ store,
  /** @type {HeaderCallbacks} */ cbs,
) {
  const others = store.allPendingPermissions().filter((p) => p.session_id !== store.selectedId)
  if (others.length === 0) {
    container.classList.add('hidden')
    container.textContent = ''
    return
  }

  container.classList.remove('hidden')
  container.textContent = ''
  const first = others[0]
  container.appendChild(el('span', {className: 'badge badge-amber'}, `${others.length} pending approval`))
  container.appendChild(el('span', null, `${first.session_name}: ${first.request.title}`))
  container.appendChild(el(
    'button',
    {
      type: 'button',
      className: 'btn btn-sm btn-amber',
      onClick: () => {
        cbs.onJumpSession(first.session_id)
      },
    },
    'Inspect',
  ))
  container.appendChild(el(
    'button',
    {
      type: 'button',
      className: 'btn btn-sm btn-primary',
      onClick: () => {
        cbs.onQuickApprove(first.session_id, first.request.permission_id, true)
      },
    },
    'Allow',
  ))
  container.appendChild(el(
    'button',
    {
      type: 'button',
      className: 'btn btn-sm btn-danger',
      onClick: () => {
        cbs.onQuickApprove(first.session_id, first.request.permission_id, false)
      },
    },
    'Deny',
  ))
}


/** @returns {void} */
export function renderWorkspaceHeader(
  /** @type {HTMLElement} */ headerEl,
  /** @type {HTMLElement} */ planEl,
  /** @type {MuxStore} */ store,
  /** @type {HeaderCallbacks} */ cbs,
) {
  headerEl.textContent = ''
  const rec = store.selectedRecord()

  if (!rec) {
    headerEl.appendChild(el(
      'div',
      {className: 'ws-header-left'},
      el('span', {className: 'ws-title'}, 'Harness Overview'),
      el('span', {className: 'badge'}, `${store.sessions.size} sessions`),
    ))
    planEl.classList.add('hidden')
    planEl.textContent = ''
    return
  }

  const s = rec.summary
  const left = el(
    'div',
    {className: 'ws-header-left'},
    el('span', {className: 'status-dot', dataset: {state: s.state}}),
    el('span', {className: 'ws-title'}, s.name),
    el('span', {className: `badge badge-${s.spec.harness}`}, `${s.spec.harness} / ${s.spec.driver_kind}`),
    el('span', {className: 'badge'}, s.state),
  )

  if (s.spec.target && s.spec.target.type === 'docker') {
    left.appendChild(el('span', {className: 'badge badge-docker'}, `docker: ${s.spec.target.container || ''}`))
  }
  if (s.model) {
    left.appendChild(el('span', {className: 'badge'}, s.model))
  }
  if (s.usage && (s.usage.input_tokens > 0 || s.usage.output_tokens > 0)) {
    left.appendChild(el(
      'span',
      {className: 'badge'},
      `${formatTokens(s.usage.input_tokens)} in / ${formatTokens(s.usage.output_tokens)} out`,
    ))
  }

  const right = el('div', {className: 'ws-header-right'})

  if (s.attach_command && s.attach_command.length > 0) {
    const cmdStr = s.attach_command.join(' ')
    right.appendChild(el(
      'button',
      {
        type: 'button',
        className: 'attach-chip',
        title: `Copy attach command: ${cmdStr}`,
        onClick: () => {
          cbs.onCopyAttach(cmdStr)
        },
      },
      `$ ${cmdStr}`,
    ))
  }

  if (s.spec.driver_kind !== 'acp' || rec.screen) {
    /** @type {Array<'chat' | 'split' | 'terminal'>} */ const modes = ['chat', 'split', 'terminal']
    const seg = el('div', {className: 'segmented'})
    for (const m of modes) {
      const label = m === 'chat' ? 'Chat' : (m === 'split' ? 'Split' : 'Terminal')
      seg.appendChild(el(
        'button',
        {
          type: 'button',
          className: store.viewMode === m ? 'active' : '',
          onClick: () => {
            cbs.onViewChange(m)
          },
        },
        label,
      ))
    }
    right.appendChild(seg)
  }

  if (s.state === 'busy' || s.state === 'waiting_permission') {
    right.appendChild(el(
      'button',
      {
        type: 'button',
        className: 'btn btn-sm btn-amber',
        onClick: () => {
          cbs.onCancel(s.session_id)
        },
      },
      'Cancel',
    ))
  }

  if (s.state === 'stopped' || s.state === 'error') {
    right.appendChild(el(
      'button',
      {
        type: 'button',
        className: 'btn btn-sm',
        onClick: () => {
          cbs.onStart(s.session_id)
        },
      },
      'Restart',
    ))
  } else {
    right.appendChild(el(
      'button',
      {
        type: 'button',
        className: 'btn btn-sm',
        onClick: () => {
          cbs.onStop(s.session_id)
        },
      },
      'Stop',
    ))
  }

  right.appendChild(el(
    'button',
    {
      type: 'button',
      className: 'btn btn-sm btn-danger',
      onClick: () => {
        cbs.onRemove(s.session_id)
      },
    },
    'Remove',
  ))

  headerEl.appendChild(left)
  headerEl.appendChild(right)

  // Plan progress bar (ACP / structured plans)
  const steps = s.plan || []
  if (steps.length > 0) {
    planEl.classList.remove('hidden')
    planEl.textContent = ''
    planEl.appendChild(el('span', {className: 'badge'}, 'Plan'))
    for (const st of steps) {
      const icon = st.status === 'completed' ? '\u2713' : (st.status === 'in_progress' ? '\u25cf' : '\u25cb')
      planEl.appendChild(el(
        'span',
        {className: 'plan-step', dataset: {status: st.status}},
        `${icon} ${st.content}`,
      ))
    }
  } else {
    planEl.classList.add('hidden')
    planEl.textContent = ''
  }
}
