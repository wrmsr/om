// @ts-check


import {el} from './dom.mjs'


////


/**
 * @typedef {import('../core/store.mjs').MuxStore} MuxStore
 */


/** @returns {void} */
export function openNewSessionModal(
  /** @type {HTMLElement} */ backdrop,
  /** @type {MuxStore} */ store,
  /** @type {(payload: Record<string, any>) => Promise<void>} */ onCreate,
) {
  backdrop.textContent = ''
  backdrop.classList.remove('hidden')

  const close = () => {
    backdrop.classList.add('hidden')
    backdrop.textContent = ''
  }

  const presetSelect = /** @type {HTMLSelectElement} */ (el('select', {id: 'new-preset'}))
  for (const p of store.presets) {
    presetSelect.appendChild(el(
      'option',
      {value: p.name},
      `${p.title} [${p.driver_kind}]${p.is_fake ? ' (fake)' : ''}`,
    ))
  }

  const nameInput = /** @type {HTMLInputElement} */ (el('input', {
    id: 'new-name',
    placeholder: 'e.g. claude-auth (auto-named if blank)',
  }))
  const cwdInput = /** @type {HTMLInputElement} */ (el('input', {
    id: 'new-cwd',
    value: store.defaultCwd,
  }))
  const argvInput = /** @type {HTMLInputElement} */ (el('input', {
    id: 'new-argv',
    placeholder: 'Optional custom argv override (space separated)',
  }))

  const targetMode = /** @type {HTMLSelectElement} */ (el(
    'select',
    {id: 'new-target-mode'},
    el('option', {value: 'local'}, 'Local Host'),
    el('option', {value: 'docker'}, 'Docker Container'),
  ))

  const dockerFields = el('div', {className: 'docker-section hidden'})
  const containerInput = /** @type {HTMLInputElement} */ (el('input', {placeholder: 'Container name or ID (e.g. dockerdev-1)'}))
  const lifecycleSelect = /** @type {HTMLSelectElement} */ (el(
    'select',
    null,
    el('option', {value: 'attach_existing'}, 'Attach existing container'),
    el('option', {value: 'ephemeral_session'}, 'Create ephemeral session container'),
  ))
  const imageInput = /** @type {HTMLInputElement} */ (el('input', {placeholder: 'Image (for ephemeral, e.g. om-dockerdev)'}))
  const userInput = /** @type {HTMLInputElement} */ (el('input', {placeholder: 'Container user (e.g. agent)'}))
  const workdirInput = /** @type {HTMLInputElement} */ (el('input', {placeholder: 'Container workdir (e.g. /work)'}))
  const envPassInput = /** @type {HTMLInputElement} */ (el('input', {placeholder: 'Env passthrough names (comma separated)'}))

  dockerFields.appendChild(el('div', {className: 'field-row'},
    el('div', {className: 'field'}, el('label', null, 'Container Name / ID'), containerInput),
    el('div', {className: 'field'}, el('label', null, 'Lifecycle'), lifecycleSelect),
  ))
  dockerFields.appendChild(el('div', {className: 'field-row'},
    el('div', {className: 'field'}, el('label', null, 'Image (ephemeral)'), imageInput),
    el('div', {className: 'field'}, el('label', null, 'User'), userInput),
  ))
  dockerFields.appendChild(el('div', {className: 'field-row'},
    el('div', {className: 'field'}, el('label', null, 'Container Workdir'), workdirInput),
    el('div', {className: 'field'}, el('label', null, 'Env Passthrough'), envPassInput),
  ))

  targetMode.addEventListener('change', () => {
    if (targetMode.value === 'docker') {
      dockerFields.classList.remove('hidden')
    } else {
      dockerFields.classList.add('hidden')
    }
  })

  const submitBtn = /** @type {HTMLButtonElement} */ (el('button', {type: 'button', className: 'btn btn-primary'}, 'Launch Session'))
  const errorBox = el('div', {className: 'item-notice hidden', dataset: {level: 'error'}})

  submitBtn.addEventListener('click', async () => {
    errorBox.classList.add('hidden')
    submitBtn.disabled = true
    try {
      /** @type {Record<string, any>} */ const payload = {
        preset: presetSelect.value,
        cwd: cwdInput.value.trim() || store.defaultCwd,
      }
      if (nameInput.value.trim()) {
        payload.name = nameInput.value.trim()
      }
      if (argvInput.value.trim()) {
        payload.argv = argvInput.value.trim().split(/\s+/)
      }
      if (targetMode.value === 'docker') {
        const container = containerInput.value.trim()
        if (!container) {
          throw new Error('Docker container name/ID is required')
        }
        payload.docker = {
          container,
          lifecycle_mode: lifecycleSelect.value,
          image: imageInput.value.trim() || null,
          user: userInput.value.trim() || null,
          workdir: workdirInput.value.trim() || null,
          env_passthrough: envPassInput.value.split(',').map((s) => s.trim()).filter(Boolean),
        }
      }
      await onCreate(payload)
      close()
    } catch (err) {
      errorBox.textContent = err instanceof Error ? err.message : String(err)
      errorBox.classList.remove('hidden')
      submitBtn.disabled = false
    }
  })

  const modal = el(
    'div',
    {className: 'modal'},
    el(
      'div',
      {className: 'modal-head'},
      el('span', null, 'New Harness Session'),
      el('button', {type: 'button', className: 'btn btn-sm btn-ghost', onClick: close}, 'Close'),
    ),
    el(
      'div',
      {className: 'modal-body'},
      el('div', {className: 'field'}, el('label', {for: 'new-preset'}, 'Harness Preset'), presetSelect),
      el('div', {className: 'field-row'},
        el('div', {className: 'field'}, el('label', {for: 'new-name'}, 'Session Name'), nameInput),
        el('div', {className: 'field'}, el('label', {for: 'new-target-mode'}, 'Execution Target'), targetMode),
      ),
      el('div', {className: 'field'}, el('label', {for: 'new-cwd'}, 'Workspace Directory (cwd)'), cwdInput),
      el('div', {className: 'field'}, el('label', {for: 'new-argv'}, 'Custom Command Override'), argvInput),
      dockerFields,
      errorBox,
    ),
    el(
      'div',
      {className: 'modal-foot'},
      el('button', {type: 'button', className: 'btn btn-ghost', onClick: close}, 'Cancel'),
      submitBtn,
    ),
  )

  backdrop.appendChild(modal)
  backdrop.onclick = (e) => {
    if (e.target === backdrop) {
      close()
    }
  }
  nameInput.focus()
}


/** @returns {void} */
export function openCommandPalette(
  /** @type {HTMLElement} */ backdrop,
  /** @type {MuxStore} */ store,
  /** @type {(sessionId: string) => void} */ onSelectSession,
  /** @type {() => void} */ onNewSession,
) {
  backdrop.textContent = ''
  backdrop.classList.remove('hidden')

  const close = () => {
    backdrop.classList.add('hidden')
    backdrop.textContent = ''
  }

  const search = /** @type {HTMLInputElement} */ (el('input', {
    className: 'filter-input',
    placeholder: 'Jump to session or action...',
  }))
  const listEl = el('div', {className: 'palette-list'})

  const rebuild = () => {
    const q = search.value.trim().toLowerCase()
    listEl.textContent = ''

    for (const rec of store.sessions.values()) {
      const s = rec.summary
      if (q && !`${s.name} ${s.spec.harness} ${s.spec.driver_kind} ${s.state}`.toLowerCase().includes(q)) {
        continue
      }
      listEl.appendChild(el(
        'button',
        {
          type: 'button',
          className: 'palette-item',
          onClick: () => {
            close()
            onSelectSession(s.session_id)
          },
        },
        el('span', null, s.name),
        el('span', {className: 'badge'}, `${s.spec.harness}/${s.spec.driver_kind} (${s.state})`),
      ))
    }

    if (!q || 'new session'.includes(q)) {
      listEl.appendChild(el(
        'button',
        {
          type: 'button',
          className: 'palette-item',
          onClick: () => {
            close()
            onNewSession()
          },
        },
        el('span', null, '+ Launch New Harness Session'),
        el('span', {className: 'badge'}, 'action'),
      ))
    }
  }

  search.addEventListener('input', rebuild)
  search.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      close()
    } else if (e.key === 'Enter') {
      const first = /** @type {HTMLButtonElement | null} */ (listEl.querySelector('.palette-item'))
      if (first) {
        first.click()
      }
    }
  })

  rebuild()
  backdrop.appendChild(el(
    'div',
    {className: 'modal'},
    el(
      'div',
      {className: 'modal-head'},
      el('span', null, 'Quick Switcher'),
      el('button', {type: 'button', className: 'btn btn-sm btn-ghost', onClick: close}, 'Esc'),
    ),
    el('div', {className: 'modal-body'}, search, listEl),
  ))
  backdrop.onclick = (e) => {
    if (e.target === backdrop) {
      close()
    }
  }
  search.focus()
}
