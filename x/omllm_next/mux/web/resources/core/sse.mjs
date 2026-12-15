// @ts-check


////


/**
 * @typedef {{
 *   id: string | null,
 *   event: string | null,
 *   data: string,
 * }} SseMessage
 */


export class SseParser {
  constructor() {
    /** @type {string} */ this._buf = ''
    /** @type {string | null} */ this._id = null
    /** @type {string | null} */ this._event = null
    /** @type {string[]} */ this._data = []
  }

  /** @returns {SseMessage[]} */
  feed(/** @type {string} */ chunk) {
    this._buf += chunk.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
    /** @type {SseMessage[]} */ const out = []

    while (true) {
      const nl = this._buf.indexOf('\n')
      if (nl < 0) {
        break
      }
      const line = this._buf.slice(0, nl)
      this._buf = this._buf.slice(nl + 1)

      if (line === '') {
        if (this._data.length > 0) {
          out.push({
            id: this._id,
            event: this._event,
            data: this._data.join('\n'),
          })
        }
        this._id = null
        this._event = null
        this._data = []
        continue
      }

      if (line.startsWith(':')) {
        continue
      }

      const colon = line.indexOf(':')
      const field = colon >= 0 ? line.slice(0, colon) : line
      let value = colon >= 0 ? line.slice(colon + 1) : ''
      if (value.startsWith(' ')) {
        value = value.slice(1)
      }

      if (field === 'id') {
        this._id = value
      } else if (field === 'event') {
        this._event = value
      } else if (field === 'data') {
        this._data.push(value)
      }
    }

    return out
  }
}


/** @returns {Promise<void>} */
export async function readSse(
  /** @type {ReadableStream<Uint8Array>} */ stream,
  /** @type {(msg: SseMessage) => void} */ onMessage,
) {
  const reader = stream.getReader()
  const decoder = new TextDecoder('utf-8')
  const parser = new SseParser()

  try {
    while (true) {
      const {done, value} = await reader.read()
      if (done) {
        break
      }
      const text = decoder.decode(value, {stream: true})
      for (const msg of parser.feed(text)) {
        onMessage(msg)
      }
    }
    const tail = decoder.decode()
    if (tail) {
      for (const msg of parser.feed(tail)) {
        onMessage(msg)
      }
    }
  } finally {
    reader.releaseLock()
  }
}
