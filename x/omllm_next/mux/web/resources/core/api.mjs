// @ts-check


import {readSse} from './sse.mjs'


////


/**
 * @typedef {{
 *   type: string,
 *   container?: string,
 *   image?: string,
 *   lifecycle_mode?: string,
 *   user?: string,
 *   workdir?: string,
 * }} ExecutionTarget
 *
 * @typedef {{
 *   name: string,
 *   harness: string,
 *   driver_kind: string,
 *   cwd: string,
 *   target?: ExecutionTarget,
 *   preset?: string,
 *   model?: string,
 * }} SessionSpec
 *
 * @typedef {{
 *   input_tokens: number,
 *   output_tokens: number,
 *   cache_read_tokens?: number,
 *   cache_creation_tokens?: number,
 *   model?: string,
 * }} TokenUsage
 *
 * @typedef {{
 *   option_id: string,
 *   label: string,
 *   kind?: string,
 *   key?: string,
 * }} PermissionOption
 *
 * @typedef {{
 *   permission_id: string,
 *   session_id: string,
 *   title: string,
 *   description?: string,
 *   tool_name?: string,
 *   tool_call_id?: string,
 *   preview?: string,
 *   options: PermissionOption[],
 *   created_at?: number,
 * }} PermissionRequest
 *
 * @typedef {{
 *   content: string,
 *   status: string,
 *   priority?: string,
 * }} PlanStep
 *
 * @typedef {{
 *   path: string,
 *   old_text?: string,
 *   new_text: string,
 * }} ToolDiff
 *
 * @typedef {{
 *   tool_call_id: string,
 *   name: string,
 *   title: string,
 *   kind?: string,
 *   status: string,
 *   raw_input?: string,
 *   raw_output?: string,
 *   diffs?: ToolDiff[],
 *   locations?: string[],
 *   is_error?: boolean,
 * }} ToolCallRecord
 *
 * @typedef {{
 *   rows: number,
 *   cols: number,
 *   lines: string[],
 *   cursor_row?: number,
 *   cursor_col?: number,
 *   cursor_visible?: boolean,
 *   in_alt_screen?: boolean,
 *   bracketed_paste?: boolean,
 *   title?: string,
 *   seq?: number,
 * }} ScreenSnapshot
 *
 * @typedef {{
 *   item_id: string,
 *   kind: 'user' | 'assistant' | 'thought' | 'tool' | 'notice' | 'permission',
 *   created_at: number,
 *   text?: string,
 *   source?: string,
 *   streaming?: boolean,
 *   tool?: ToolCallRecord,
 *   permission?: PermissionRequest,
 *   permission_resolved?: string,
 *   level?: string,
 * }} TranscriptItem
 *
 * @typedef {{
 *   session_id: string,
 *   name: string,
 *   spec: SessionSpec,
 *   state: string,
 *   created_at: number,
 *   updated_at: number,
 *   last_activity_at: number,
 *   model?: string,
 *   usage?: TokenUsage,
 *   pending_permissions?: PermissionRequest[],
 *   plan?: PlanStep[],
 *   attach_command?: string[],
 *   error?: string,
 *   item_count?: number,
 *   has_screen?: boolean,
 * }} SessionSummary
 *
 * @typedef {{
 *   summary: SessionSummary,
 *   items: TranscriptItem[],
 *   screen?: ScreenSnapshot | null,
 * }} SessionDetail
 *
 * @typedef {{
 *   name: string,
 *   title: string,
 *   description: string,
 *   harness: string,
 *   driver_kind: string,
 *   default_argv: string[],
 *   is_fake?: boolean,
 * }} HarnessPreset
 *
 * @typedef {{
 *   seq: number,
 *   ts: number,
 *   session_id?: string | null,
 *   event: Record<string, any>,
 * }} MuxEventEnvelope
 *
 * @typedef {{
 *   last_seq: number,
 *   sessions: SessionSummary[],
 *   presets: HarnessPreset[],
 * }} HubSnapshot
 */


export class ApiError extends Error {
  constructor(/** @type {number} */ status, /** @type {string} */ message) {
    super(message)
    /** @type {number} */ this.status = status
  }
}


export class MuxApi {
  constructor(/** @type {string} */ token) {
    /** @type {string} */ this._token = token
  }

  /** @returns {Record<string, string>} */
  _headers(/** @type {boolean} */ hasBody) {
    /** @type {Record<string, string>} */ const h = {
      'x-omllm-mux-token': this._token,
    }
    if (hasBody) {
      h['content-type'] = 'application/json'
    }
    return h
  }

  /** @returns {Promise<any>} */
  async _json(/** @type {string} */ method, /** @type {string} */ path, /** @type {any} */ body = undefined) {
    const hasBody = body !== undefined
    const resp = await fetch(path, {
      method,
      headers: this._headers(hasBody),
      body: hasBody ? JSON.stringify(body) : undefined,
      cache: 'no-store',
    })
    const text = await resp.text()
    /** @type {any} */ let parsed = {}
    if (text.trim()) {
      try {
        parsed = JSON.parse(text)
      } catch {
        parsed = {error: text}
      }
    }
    if (!resp.ok) {
      const msg = parsed && typeof parsed.error === 'string' ? parsed.error : `HTTP ${resp.status}`
      throw new ApiError(resp.status, msg)
    }
    return parsed
  }

  /** @returns {Promise<{default_cwd: string, version: string, last_seq: number}>} */
  getInfo() {
    return this._json('GET', '/api/info')
  }

  /** @returns {Promise<HubSnapshot>} */
  getState() {
    return this._json('GET', '/api/state')
  }

  /** @returns {Promise<SessionDetail>} */
  getSession(/** @type {string} */ sessionId) {
    return this._json('GET', `/api/sessions/${encodeURIComponent(sessionId)}`)
  }

  /** @returns {Promise<SessionSummary>} */
  createSession(/** @type {Record<string, any>} */ payload) {
    return this._json('POST', '/api/sessions', payload)
  }

  /** @returns {Promise<{ok: boolean}>} */
  sendPrompt(/** @type {string} */ sessionId, /** @type {string} */ text) {
    return this._json('POST', `/api/sessions/${encodeURIComponent(sessionId)}/prompt`, {
      text,
      source: 'web',
    })
  }

  /** @returns {Promise<{ok: boolean}>} */
  cancelSession(/** @type {string} */ sessionId) {
    return this._json('POST', `/api/sessions/${encodeURIComponent(sessionId)}/cancel`)
  }

  /** @returns {Promise<{ok: boolean}>} */
  respondPermission(
    /** @type {string} */ sessionId,
    /** @type {string} */ permissionId,
    /** @type {string | null} */ optionId,
    /** @type {boolean} */ allow,
  ) {
    return this._json('POST', `/api/sessions/${encodeURIComponent(sessionId)}/permission`, {
      permission_id: permissionId,
      option_id: optionId,
      allow,
      source: 'web',
    })
  }

  /** @returns {Promise<{ok: boolean}>} */
  sendRawInput(/** @type {string} */ sessionId, /** @type {string} */ data) {
    return this._json('POST', `/api/sessions/${encodeURIComponent(sessionId)}/raw`, {data})
  }

  /** @returns {Promise<SessionSummary>} */
  stopSession(/** @type {string} */ sessionId) {
    return this._json('POST', `/api/sessions/${encodeURIComponent(sessionId)}/stop`)
  }

  /** @returns {Promise<SessionSummary>} */
  startSession(/** @type {string} */ sessionId) {
    return this._json('POST', `/api/sessions/${encodeURIComponent(sessionId)}/start`)
  }

  /** @returns {Promise<{ok: boolean}>} */
  removeSession(/** @type {string} */ sessionId) {
    return this._json('DELETE', `/api/sessions/${encodeURIComponent(sessionId)}`)
  }

  /** @returns {Promise<void>} */
  async streamEvents(
    /** @type {number} */ after,
    /** @type {(env: MuxEventEnvelope) => void} */ onEnvelope,
    /** @type {AbortSignal} */ signal,
  ) {
    const resp = await fetch(`/api/events/stream?after=${after}`, {
      method: 'GET',
      headers: this._headers(false),
      cache: 'no-store',
      signal,
    })
    if (!resp.ok) {
      throw new ApiError(resp.status, `SSE HTTP ${resp.status}`)
    }
    if (!resp.body) {
      throw new ApiError(500, 'Missing SSE response body')
    }
    await readSse(resp.body, (msg) => {
      if (!msg.data) {
        return
      }
      /** @type {MuxEventEnvelope} */ const env = JSON.parse(msg.data)
      onEnvelope(env)
    })
  }
}
