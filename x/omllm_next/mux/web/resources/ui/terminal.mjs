// @ts-check


import {el} from './dom.mjs'


////


/**
 * @typedef {import('../core/store.mjs').MuxStore} MuxStore
 */


/** @returns {void} */
export function renderTerminalPane(
  /** @type {HTMLElement} */ container,
  /** @type {MuxStore} */ store,
  /** @type {(sessionId: string, data: string) => void} */ onSendRaw,
) {
  const rec = store.selectedRecord()
  if (!rec) {
    container.textContent = ''
    return
  }

  const sid = rec.summary.session_id
  const scr = rec.screen

  // Preserve raw input field value if user is typing into it.
  const prevInput = /** @type {HTMLInputElement | null} */ (container.querySelector('.term-raw-input'))
  const prevValue = prevInput ? prevInput.value : ''
  const hadFocus = prevInput !== null && document.activeElement === prevInput

  container.textContent = ''

  const meta = scr
    ? `${scr.cols}x${scr.rows} | cursor ${scr.cursor_row},${scr.cursor_col}${scr.in_alt_screen ? ' | alt' : ''}`
    : 'No live PTY/tmux screen for this driver'

  /** @type {Array<[string, string]>} */ const quickKeys = [
    ['Ctrl+C', '\x03'],
    ['Enter', '\r'],
    ['Esc', '\x1b'],
    ['y', 'y\r'],
    ['n', 'n\r'],
    ['Tab', '\t'],
  ]

  const keyBar = el('div', {className: 'term-keys'})
  for (const [label, seq] of quickKeys) {
    keyBar.appendChild(el(
      'button',
      {
        type: 'button',
        className: 'btn btn-sm btn-ghost',
        disabled: rec.summary.spec.driver_kind === 'acp',
        onClick: () => {
          onSendRaw(sid, seq)
        },
      },
      label,
    ))
  }

  container.appendChild(el(
    'div',
    {className: 'term-toolbar'},
    el('span', {className: 'badge'}, meta),
    keyBar,
  ))

  const screenText = scr ? (scr.lines || []).join('\n') : '(ACP sessions communicate over JSON-RPC stdio without a TTY.)'
  const grid = el('pre', {className: 'term-grid'}, screenText)
  container.appendChild(grid)

  if (rec.summary.spec.driver_kind !== 'acp') {
    const input = /** @type {HTMLInputElement} */ (el('input', {
      type: 'text',
      className: 'term-raw-input',
      placeholder: 'Send raw line directly to TTY (escape hatch)...',
      value: prevValue,
    }))
    const sendNow = () => {
      const v = input.value
      input.value = ''
      onSendRaw(sid, v + '\r')
    }
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault()
        sendNow()
      }
    })
    container.appendChild(el(
      'div',
      {className: 'term-raw-bar'},
      input,
      el('button', {type: 'button', className: 'btn btn-sm', onClick: sendNow}, 'Send Raw'),
    ))
    if (hadFocus) {
      input.focus()
    }
  }
}
