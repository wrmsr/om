// @ts-check


import {el} from './dom.mjs'


////


/**
 * @typedef {import('../core/store.mjs').MuxStore} MuxStore
 */


export class ComposerView {
  constructor(
    /** @type {HTMLElement} */ container,
    /** @type {(text: string) => Promise<void>} */ onSubmit,
    /** @type {() => void} */ onCancel,
  ) {
    /** @type {HTMLElement} */ this._container = container
    /** @type {(text: string) => Promise<void>} */ this._onSubmit = onSubmit
    /** @type {() => void} */ this._onCancel = onCancel
    /** @type {string[]} */ this._history = []
    /** @type {number} */ this._histIdx = -1
    /** @type {string} */ this._draft = ''

    /** @type {HTMLElement} */ this._targetLabel = el('span', null, 'No session selected')
    /** @type {HTMLTextAreaElement} */ this._textarea = /** @type {HTMLTextAreaElement} */ (el('textarea', {
      className: 'composer-input',
      rows: '1',
      placeholder: 'Send a prompt... (Enter to send, Shift+Enter for newline, /split, /term, /raw ...)',
    }))
    /** @type {HTMLButtonElement} */ this._sendBtn = /** @type {HTMLButtonElement} */ (el(
      'button',
      {type: 'button', className: 'btn btn-primary'},
      'Send',
    ))

    this._textarea.addEventListener('input', () => {
      this._autoSize()
    })
    this._textarea.addEventListener('keydown', (e) => {
      this._onKeyDown(e)
    })
    this._sendBtn.addEventListener('click', () => {
      void this._submit()
    })

    this._container.textContent = ''
    this._container.appendChild(el(
      'div',
      {className: 'composer-meta'},
      this._targetLabel,
      el('span', null, 'Alt+1..9 switch | Ctrl+K palette | Esc cancel'),
    ))
    this._container.appendChild(el(
      'div',
      {className: 'composer-box'},
      this._textarea,
      this._sendBtn,
    ))
  }

  /** @returns {void} */
  focus() {
    this._textarea.focus()
  }

  /** @returns {void} */
  _autoSize() {
    this._textarea.style.height = 'auto'
    this._textarea.style.height = `${Math.min(220, Math.max(40, this._textarea.scrollHeight))}px`
  }

  /** @returns {void} */
  _onKeyDown(/** @type {KeyboardEvent} */ e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      void this._submit()
      return
    }
    if (e.key === 'Escape') {
      e.preventDefault()
      this._onCancel()
      return
    }
    if (e.key === 'ArrowUp' && this._textarea.selectionStart === 0 && this._textarea.selectionEnd === 0) {
      if (this._history.length > 0) {
        e.preventDefault()
        if (this._histIdx === -1) {
          this._draft = this._textarea.value
          this._histIdx = this._history.length - 1
        } else if (this._histIdx > 0) {
          this._histIdx -= 1
        }
        this._textarea.value = this._history[this._histIdx]
        this._autoSize()
      }
      return
    }
    if (e.key === 'ArrowDown' && this._histIdx !== -1 && this._textarea.selectionStart === this._textarea.value.length) {
      e.preventDefault()
      if (this._histIdx < this._history.length - 1) {
        this._histIdx += 1
        this._textarea.value = this._history[this._histIdx]
      } else {
        this._histIdx = -1
        this._textarea.value = this._draft
      }
      this._autoSize()
    }
  }

  /** @returns {Promise<void>} */
  async _submit() {
    const val = this._textarea.value.trim()
    if (!val) {
      return
    }
    this._history.push(val)
    if (this._history.length > 200) {
      this._history.shift()
    }
    this._histIdx = -1
    this._draft = ''
    this._textarea.value = ''
    this._autoSize()
    await this._onSubmit(val)
  }

  /** @returns {void} */
  update(/** @type {MuxStore} */ store) {
    const rec = store.selectedRecord()
    if (!rec) {
      this._targetLabel.textContent = 'Select or create a session to send prompts'
      this._textarea.disabled = true
      this._sendBtn.disabled = true
      return
    }
    const s = rec.summary
    const busy = s.state === 'busy' || s.state === 'waiting_permission' || s.state === 'starting'
    const stopped = s.state === 'stopped' || s.state === 'error'
    this._targetLabel.textContent = `Target: ${s.name} [${s.spec.harness} / ${s.spec.driver_kind}] (${s.state})`
    this._textarea.disabled = stopped
    this._sendBtn.disabled = stopped || busy
    this._textarea.placeholder = busy
      ? `${s.name} is ${s.state}... (Esc to cancel, or /raw <text> for TTY input)`
      : `Message ${s.name}... (Enter to send, Shift+Enter for newline)`
  }
}
