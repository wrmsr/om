// @ts-check


import {
  ApiError,
  MuxApi,
} from './core/api.mjs'

import {MuxStore} from './core/store.mjs'

import {ComposerView} from './ui/composer.mjs'

import {
  renderAttentionStrip,
  renderWorkspaceHeader,
} from './ui/header.mjs'

import {
  openCommandPalette,
  openNewSessionModal,
} from './ui/modal.mjs'

import {renderSidebar} from './ui/sidebar.mjs'

import {renderTerminalPane} from './ui/terminal.mjs'

import {renderTranscript} from './ui/transcript.mjs'


////


/** @returns {HTMLElement} */
function mustEl(/** @type {string} */ id) {
  const node = document.getElementById(id)
  if (!node) {
    throw new Error(`Missing required element #${id}`)
  }
  return node
}


class MuxWebApp {
  constructor() {
    const meta = document.querySelector('meta[name="omllm-mux-token"]')
    const token = meta ? (meta.getAttribute('content') || '') : ''

    /** @type {MuxApi} */ this._api = new MuxApi(token)
    /** @type {MuxStore} */ this._store = new MuxStore()

    /** @type {HTMLElement} */ this._connPill = mustEl('conn-pill')
    /** @type {HTMLInputElement} */ this._filterInput = /** @type {HTMLInputElement} */ (mustEl('session-filter'))
    /** @type {HTMLElement} */ this._filterPills = mustEl('filter-pills')
    /** @type {HTMLElement} */ this._sessionList = mustEl('session-list')
    /** @type {HTMLElement} */ this._attentionStrip = mustEl('attention-strip')
    /** @type {HTMLElement} */ this._wsHeader = mustEl('ws-header')
    /** @type {HTMLElement} */ this._planBar = mustEl('plan-bar')
    /** @type {HTMLElement} */ this._wsBody = mustEl('ws-body')
    /** @type {HTMLElement} */ this._transcriptPane = mustEl('transcript-pane')
    /** @type {HTMLElement} */ this._transcript = mustEl('transcript')
    /** @type {HTMLElement} */ this._terminalPane = mustEl('terminal-pane')
    /** @type {HTMLElement} */ this._toast = mustEl('toast')
    /** @type {HTMLElement} */ this._modalBackdrop = mustEl('modal-backdrop')

    /** @type {ComposerView} */ this._composer = new ComposerView(
      mustEl('composer-wrap'),
      (text) => this._handleComposerSubmit(text),
      () => {
        if (this._store.selectedId) {
          void this._cancelSession(this._store.selectedId)
        }
      },
    )

    /** @type {AbortController | null} */ this._sseAbort = null
    /** @type {number} */ this._reconnectDelayMs = 1000
    /** @type {number | null} */ this._reconnectTimer = null
    /** @type {number | null} */ this._toastTimer = null
    /** @type {boolean} */ this._rafScheduled = false
    /** @type {{sidebar: boolean, header: boolean, transcript: boolean, terminal: boolean, attention: boolean}} */
    this._dirty = {sidebar: true, header: true, transcript: true, terminal: true, attention: true}

    this._bindEvents()
  }

  /** @returns {void} */
  _bindEvents() {
    this._filterInput.addEventListener('input', () => {
      this._store.filterText = this._filterInput.value
      this._scheduleRender({sidebar: true})
    })

    this._filterPills.addEventListener('click', (e) => {
      const target = /** @type {HTMLElement | null} */ (e.target)
      if (!target) {
        return
      }
      const btn = /** @type {HTMLButtonElement | null} */ (target.closest('button[data-filter]'))
      if (!btn) {
        return
      }
      const mode = /** @type {'all' | 'attention' | 'busy' | 'idle'} */ (btn.dataset.filter || 'all')
      this._store.filterMode = mode
      for (const b of this._filterPills.querySelectorAll('button')) {
        b.classList.toggle('active', b === btn)
      }
      this._scheduleRender({sidebar: true})
    })

    mustEl('btn-new-session').addEventListener('click', () => {
      this._openNewModal()
    })
    mustEl('btn-palette').addEventListener('click', () => {
      this._openPalette()
    })

    window.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        this._openPalette()
        return
      }
      if (e.altKey && e.key >= '1' && e.key <= '9') {
        const idx = Number(e.key) - 1
        const recs = this._store.filteredSessions()
        if (idx < recs.length) {
          e.preventDefault()
          void this._selectSession(recs[idx].summary.session_id)
        }
      }
    })

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) {
        this._stopStream()
      } else {
        void this._refreshAndStream()
      }
    })
  }

  /** @returns {void} */
  _showToast(/** @type {string} */ msg) {
    this._toast.textContent = msg
    this._toast.classList.remove('hidden')
    if (this._toastTimer !== null) {
      window.clearTimeout(this._toastTimer)
    }
    this._toastTimer = window.setTimeout(() => {
      this._toast.classList.add('hidden')
      this._toastTimer = null
    }, 3200)
  }

  /** @returns {void} */
  _setConnState(/** @type {'connecting' | 'live' | 'error' | 'offline'} */ state, /** @type {string} */ label) {
    this._connPill.dataset.state = state
    this._connPill.textContent = label
  }

  /** @returns {void} */
  _scheduleRender(/** @type {Partial<typeof this._dirty>} */ flags) {
    if (flags.sidebar) { this._dirty.sidebar = true }
    if (flags.header) { this._dirty.header = true }
    if (flags.transcript) { this._dirty.transcript = true }
    if (flags.terminal) { this._dirty.terminal = true }
    if (flags.attention) { this._dirty.attention = true }

    if (this._rafScheduled) {
      return
    }
    this._rafScheduled = true
    window.requestAnimationFrame(() => {
      this._rafScheduled = false
      this._flushRender()
    })
  }

  /** @returns {void} */
  _flushRender() {
    const d = this._dirty
    this._dirty = {sidebar: false, header: false, transcript: false, terminal: false, attention: false}

    const headerCbs = {
      onViewChange: (/** @type {'chat' | 'split' | 'terminal'} */ mode) => {
        this._store.viewMode = mode
        this._wsBody.dataset.view = mode
        this._scheduleRender({header: true, terminal: true})
      },
      onCancel: (/** @type {string} */ sid) => {
        void this._cancelSession(sid)
      },
      onStop: (/** @type {string} */ sid) => {
        void this._stopSession(sid)
      },
      onStart: (/** @type {string} */ sid) => {
        void this._startSession(sid)
      },
      onRemove: (/** @type {string} */ sid) => {
        void this._removeSession(sid)
      },
      onCopyAttach: (/** @type {string} */ cmd) => {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          void navigator.clipboard.writeText(cmd)
        }
        this._showToast(`Copied: ${cmd}`)
      },
      onJumpSession: (/** @type {string} */ sid) => {
        void this._selectSession(sid)
      },
      onQuickApprove: (/** @type {string} */ sid, /** @type {string} */ pid, /** @type {boolean} */ allow) => {
        void this._respondPermission(sid, pid, null, allow)
      },
    }

    if (d.sidebar) {
      renderSidebar(this._sessionList, this._store, (sid) => {
        void this._selectSession(sid)
      })
    }

    if (d.attention) {
      renderAttentionStrip(this._attentionStrip, this._store, headerCbs)
    }

    if (d.header) {
      const rec = this._store.selectedRecord()
      if (rec && rec.summary.spec.driver_kind === 'acp' && !rec.screen && this._store.viewMode !== 'chat') {
        this._store.viewMode = 'chat'
      }
      this._wsBody.dataset.view = this._store.viewMode
      renderWorkspaceHeader(this._wsHeader, this._planBar, this._store, headerCbs)
      this._composer.update(this._store)
    }

    if (d.transcript) {
      renderTranscript(this._transcriptPane, this._transcript, this._store, {
        onPermission: (sid, pid, optId, allow) => {
          void this._respondPermission(sid, pid, optId, allow)
        },
        onQuickLaunch: (preset) => {
          void this._createSession({preset, cwd: this._store.defaultCwd})
        },
        onOpenNewModal: () => {
          this._openNewModal()
        },
      })
    }

    if (d.terminal) {
      renderTerminalPane(this._terminalPane, this._store, (sid, data) => {
        void this._sendRaw(sid, data)
      })
    }
  }

  /** @returns {void} */
  _openNewModal() {
    openNewSessionModal(this._modalBackdrop, this._store, async (payload) => {
      await this._createSession(payload)
    })
  }

  /** @returns {void} */
  _openPalette() {
    openCommandPalette(
      this._modalBackdrop,
      this._store,
      (sid) => {
        void this._selectSession(sid)
      },
      () => {
        this._openNewModal()
      },
    )
  }

  /** @returns {Promise<void>} */
  async _selectSession(/** @type {string} */ sessionId) {
    this._store.select(sessionId)
    const rec = this._store.selectedRecord()
    if (rec && !rec.loaded) {
      try {
        const detail = await this._api.getSession(sessionId)
        this._store.applySessionDetail(detail)
      } catch (err) {
        this._showToast(err instanceof Error ? err.message : String(err))
      }
    }
    this._scheduleRender({sidebar: true, header: true, transcript: true, terminal: true, attention: true})
    this._composer.focus()
  }

  /** @returns {Promise<void>} */
  async _createSession(/** @type {Record<string, any>} */ payload) {
    const summary = await this._api.createSession(payload)
    this._showToast(`Started session "${summary.name}"`)
    const detail = await this._api.getSession(summary.session_id)
    this._store.applySessionDetail(detail)
    this._store.select(summary.session_id)
    this._scheduleRender({sidebar: true, header: true, transcript: true, terminal: true, attention: true})
    this._composer.focus()
  }

  /** @returns {Promise<void>} */
  async _handleComposerSubmit(/** @type {string} */ text) {
    const sid = this._store.selectedId
    if (text === '/new') {
      this._openNewModal()
      return
    }
    if (!sid) {
      this._showToast('No session selected')
      return
    }
    if (text === '/cancel') {
      await this._cancelSession(sid)
      return
    }
    if (text === '/stop') {
      await this._stopSession(sid)
      return
    }
    if (text === '/split' || text === '/chat' || text === '/term') {
      this._store.viewMode = text === '/split' ? 'split' : (text === '/term' ? 'terminal' : 'chat')
      this._wsBody.dataset.view = this._store.viewMode
      this._scheduleRender({header: true, terminal: true})
      return
    }
    if (text.startsWith('/raw ')) {
      await this._sendRaw(sid, text.slice(5) + '\r')
      return
    }

    try {
      await this._api.sendPrompt(sid, text)
    } catch (err) {
      this._showToast(err instanceof Error ? err.message : String(err))
    }
  }

  /** @returns {Promise<void>} */
  async _cancelSession(/** @type {string} */ sid) {
    try {
      await this._api.cancelSession(sid)
      this._showToast('Sent cancel signal')
    } catch (err) {
      this._showToast(err instanceof Error ? err.message : String(err))
    }
  }

  /** @returns {Promise<void>} */
  async _stopSession(/** @type {string} */ sid) {
    try {
      await this._api.stopSession(sid)
      this._showToast('Session stopped')
    } catch (err) {
      this._showToast(err instanceof Error ? err.message : String(err))
    }
  }

  /** @returns {Promise<void>} */
  async _startSession(/** @type {string} */ sid) {
    try {
      await this._api.startSession(sid)
      this._showToast('Session restarted')
    } catch (err) {
      this._showToast(err instanceof Error ? err.message : String(err))
    }
  }

  /** @returns {Promise<void>} */
  async _removeSession(/** @type {string} */ sid) {
    try {
      await this._api.removeSession(sid)
      this._showToast('Session removed')
    } catch (err) {
      this._showToast(err instanceof Error ? err.message : String(err))
    }
  }

  /** @returns {Promise<void>} */
  async _respondPermission(
    /** @type {string} */ sid,
    /** @type {string} */ permId,
    /** @type {string | null} */ optionId,
    /** @type {boolean} */ allow,
  ) {
    try {
      await this._api.respondPermission(sid, permId, optionId, allow)
    } catch (err) {
      this._showToast(err instanceof Error ? err.message : String(err))
    }
  }

  /** @returns {Promise<void>} */
  async _sendRaw(/** @type {string} */ sid, /** @type {string} */ data) {
    try {
      await this._api.sendRawInput(sid, data)
    } catch (err) {
      this._showToast(err instanceof Error ? err.message : String(err))
    }
  }

  /** @returns {void} */
  _stopStream() {
    if (this._reconnectTimer !== null) {
      window.clearTimeout(this._reconnectTimer)
      this._reconnectTimer = null
    }
    if (this._sseAbort) {
      this._sseAbort.abort()
      this._sseAbort = null
    }
  }

  /** @returns {Promise<void>} */
  async _refreshAndStream() {
    this._stopStream()
    this._setConnState('connecting', 'connecting')
    try {
      const [info, snap] = await Promise.all([
        this._api.getInfo(),
        this._api.getState(),
      ])
      this._store.defaultCwd = info.default_cwd || '.'
      this._store.applySnapshot(snap)
      if (this._store.selectedId) {
        const detail = await this._api.getSession(this._store.selectedId)
        this._store.applySessionDetail(detail)
      }
      this._scheduleRender({sidebar: true, header: true, transcript: true, terminal: true, attention: true})
      this._reconnectDelayMs = 1000
      this._startStream()
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        this._setConnState('error', 'unauthorized')
        this._showToast('Authentication failed - reload with valid ?token=')
        return
      }
      this._setConnState('offline', 'reconnecting')
      this._scheduleReconnect()
    }
  }

  /** @returns {void} */
  _startStream() {
    if (document.hidden) {
      return
    }
    const ctrl = new AbortController()
    this._sseAbort = ctrl
    this._setConnState('live', 'live')

    this._api.streamEvents(
      this._store.lastSeq,
      (env) => {
        const dirty = this._store.applyEnvelope(env)
        if (this._store.shutdown) {
          this._setConnState('offline', 'ended')
          this._stopStream()
        }
        this._scheduleRender(dirty)
      },
      ctrl.signal,
    ).then(() => {
      if (!ctrl.signal.aborted && !this._store.shutdown) {
        this._setConnState('offline', 'reconnecting')
        this._scheduleReconnect()
      }
    }).catch((err) => {
      if (ctrl.signal.aborted) {
        return
      }
      if (err instanceof ApiError && err.status === 403) {
        this._setConnState('error', 'unauthorized')
        return
      }
      this._setConnState('offline', 'reconnecting')
      this._scheduleReconnect()
    })
  }

  /** @returns {void} */
  _scheduleReconnect() {
    if (this._reconnectTimer !== null || document.hidden || this._store.shutdown) {
      return
    }
    const delay = this._reconnectDelayMs
    this._reconnectDelayMs = Math.min(15000, this._reconnectDelayMs * 2)
    this._reconnectTimer = window.setTimeout(() => {
      this._reconnectTimer = null
      void this._refreshAndStream()
    }, delay)
  }

  /** @returns {Promise<void>} */
  async start() {
    await this._refreshAndStream()
  }
}

const app = new MuxWebApp()
void app.start()
