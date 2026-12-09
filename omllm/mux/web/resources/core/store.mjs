// @ts-check


////


/**
 * @typedef {import('./api.mjs').HubSnapshot} HubSnapshot
 * @typedef {import('./api.mjs').HarnessPreset} HarnessPreset
 * @typedef {import('./api.mjs').MuxEventEnvelope} MuxEventEnvelope
 * @typedef {import('./api.mjs').PermissionRequest} PermissionRequest
 * @typedef {import('./api.mjs').ScreenSnapshot} ScreenSnapshot
 * @typedef {import('./api.mjs').SessionDetail} SessionDetail
 * @typedef {import('./api.mjs').SessionSummary} SessionSummary
 * @typedef {import('./api.mjs').TranscriptItem} TranscriptItem
 *
 * @typedef {{
 *   summary: SessionSummary,
 *   items: TranscriptItem[],
 *   itemIndex: Map<string, number>,
 *   screen: ScreenSnapshot | null,
 *   loaded: boolean,
 *   unread: number,
 * }} SessionRecord
 */


export class MuxStore {
  constructor() {
    /** @type {Map<string, SessionRecord>} */ this.sessions = new Map()
    /** @type {HarnessPreset[]} */ this.presets = []
    /** @type {string | null} */ this.selectedId = null
    /** @type {number} */ this.lastSeq = 0
    /** @type {string} */ this.defaultCwd = '.'
    /** @type {'all' | 'attention' | 'busy' | 'idle'} */ this.filterMode = 'all'
    /** @type {string} */ this.filterText = ''
    /** @type {'chat' | 'split' | 'terminal'} */ this.viewMode = 'chat'
    /** @type {boolean} */ this.shutdown = false
  }

  /** @returns {void} */
  applySnapshot(/** @type {HubSnapshot} */ snap) {
    this.lastSeq = Math.max(this.lastSeq, snap.last_seq || 0)
    this.presets = snap.presets || []

    /** @type {Set<string>} */ const keep = new Set()
    for (const s of snap.sessions || []) {
      keep.add(s.session_id)
      const existing = this.sessions.get(s.session_id)
      if (existing) {
        existing.summary = s
      } else {
        this.sessions.set(s.session_id, {
          summary: s,
          items: [],
          itemIndex: new Map(),
          screen: null,
          loaded: false,
          unread: 0,
        })
      }
    }

    for (const sid of Array.from(this.sessions.keys())) {
      if (!keep.has(sid)) {
        this.sessions.delete(sid)
      }
    }

    if (this.selectedId && !this.sessions.has(this.selectedId)) {
      this.selectedId = null
    }
    if (!this.selectedId && this.sessions.size > 0) {
      const first = this.sessions.keys().next().value
      if (first) {
        this.selectedId = first
      }
    }
  }

  /** @returns {void} */
  applySessionDetail(/** @type {SessionDetail} */ detail) {
    const sid = detail.summary.session_id
    /** @type {Map<string, number>} */ const idx = new Map()
    const items = (detail.items || []).map((it, i) => {
      idx.set(it.item_id, i)
      return it
    })

    const existing = this.sessions.get(sid)
    const unread = existing && sid !== this.selectedId ? existing.unread : 0
    this.sessions.set(sid, {
      summary: detail.summary,
      items,
      itemIndex: idx,
      screen: detail.screen || null,
      loaded: true,
      unread,
    })
  }

  /** @returns {void} */
  select(/** @type {string | null} */ sessionId) {
    this.selectedId = sessionId
    if (sessionId) {
      const rec = this.sessions.get(sessionId)
      if (rec) {
        rec.unread = 0
      }
    }
  }

  /** @returns {SessionRecord | null} */
  selectedRecord() {
    if (!this.selectedId) {
      return null
    }
    return this.sessions.get(this.selectedId) || null
  }

  /** @returns {SessionRecord[]} */
  filteredSessions() {
    const q = this.filterText.trim().toLowerCase()
    /** @type {SessionRecord[]} */ const out = []
    for (const rec of this.sessions.values()) {
      const s = rec.summary
      if (q) {
        const hay = `${s.name} ${s.spec.harness} ${s.spec.driver_kind} ${s.spec.cwd}`.toLowerCase()
        if (!hay.includes(q)) {
          continue
        }
      }
      if (this.filterMode === 'attention') {
        const needs = (s.pending_permissions && s.pending_permissions.length > 0) || s.state === 'error'
        if (!needs) {
          continue
        }
      } else if (this.filterMode === 'busy') {
        if (s.state !== 'busy' && s.state !== 'starting' && s.state !== 'waiting_permission') {
          continue
        }
      } else if (this.filterMode === 'idle') {
        if (s.state !== 'idle') {
          continue
        }
      }
      out.push(rec)
    }
    return out
  }

  /** @returns {Array<{session_id: string, session_name: string, request: PermissionRequest}>} */
  allPendingPermissions() {
    /** @type {Array<{session_id: string, session_name: string, request: PermissionRequest}>} */ const out = []
    for (const rec of this.sessions.values()) {
      for (const req of rec.summary.pending_permissions || []) {
        out.push({
          session_id: rec.summary.session_id,
          session_name: rec.summary.name,
          request: req,
        })
      }
    }
    return out
  }

  /** @returns {void} */
  _upsertItem(/** @type {SessionRecord} */ rec, /** @type {TranscriptItem} */ item) {
    const pos = rec.itemIndex.get(item.item_id)
    if (pos !== undefined) {
      rec.items[pos] = item
    } else {
      rec.itemIndex.set(item.item_id, rec.items.length)
      rec.items.push(item)
    }
    rec.summary = {
      ...rec.summary,
      item_count: rec.items.length,
    }
  }

  /**
   * Apply a single `MuxEventEnvelope`. Returns flags describing what changed so views can update minimally.
   *
   * @returns {{sidebar: boolean, header: boolean, transcript: boolean, terminal: boolean, attention: boolean}}
   */
  applyEnvelope(/** @type {MuxEventEnvelope} */ env) {
    const dirty = {
      sidebar: false,
      header: false,
      transcript: false,
      terminal: false,
      attention: false,
    }
    if (env.seq <= this.lastSeq) {
      return dirty
    }
    this.lastSeq = env.seq

    const ev = env.event
    const etype = ev.type
    const sid = env.session_id || null

    if (etype === 'shutdown') {
      this.shutdown = true
      dirty.sidebar = true
      return dirty
    }

    if (etype === 'session_created' && ev.summary) {
      /** @type {SessionSummary} */ const summary = ev.summary
      if (!this.sessions.has(summary.session_id)) {
        this.sessions.set(summary.session_id, {
          summary,
          items: [],
          itemIndex: new Map(),
          screen: null,
          loaded: true,
          unread: 0,
        })
      }
      if (!this.selectedId) {
        this.selectedId = summary.session_id
      }
      dirty.sidebar = true
      dirty.header = true
      return dirty
    }

    if (etype === 'session_removed' && sid) {
      this.sessions.delete(sid)
      if (this.selectedId === sid) {
        const next = this.sessions.keys().next().value || null
        this.selectedId = next
        dirty.transcript = true
        dirty.terminal = true
      }
      dirty.sidebar = true
      dirty.header = true
      dirty.attention = true
      return dirty
    }

    if (!sid) {
      return dirty
    }
    const rec = this.sessions.get(sid)
    if (!rec) {
      return dirty
    }

    const isSelected = sid === this.selectedId
    rec.summary = {
      ...rec.summary,
      updated_at: env.ts,
      last_activity_at: env.ts,
    }

    if (etype === 'session_state') {
      rec.summary = {
        ...rec.summary,
        state: ev.state,
        error: ev.error !== undefined ? ev.error : (ev.state === 'idle' ? undefined : rec.summary.error),
        attach_command: ev.attach_command || rec.summary.attach_command,
      }
      dirty.sidebar = true
      dirty.attention = true
      if (isSelected) {
        dirty.header = true
      }
      return dirty
    }

    if (etype === 'user_message') {
      this._upsertItem(rec, {
        item_id: ev.item_id,
        kind: 'user',
        created_at: env.ts,
        text: ev.text || '',
        source: ev.source || 'web',
      })
      dirty.sidebar = true
      if (isSelected) {
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'assistant_start') {
      this._upsertItem(rec, {
        item_id: ev.item_id,
        kind: 'assistant',
        created_at: env.ts,
        text: '',
        streaming: true,
      })
      if (isSelected) {
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'assistant_delta') {
      const pos = rec.itemIndex.get(ev.item_id)
      if (pos !== undefined) {
        const cur = rec.items[pos]
        rec.items[pos] = {
          ...cur,
          text: (cur.text || '') + (ev.text || ''),
          streaming: true,
        }
      } else {
        this._upsertItem(rec, {
          item_id: ev.item_id,
          kind: 'assistant',
          created_at: env.ts,
          text: ev.text || '',
          streaming: true,
        })
      }
      if (isSelected) {
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'assistant_end') {
      const pos = rec.itemIndex.get(ev.item_id)
      if (pos !== undefined) {
        const cur = rec.items[pos]
        rec.items[pos] = {
          ...cur,
          text: ev.text !== undefined ? ev.text : cur.text,
          streaming: false,
        }
      } else if (ev.text) {
        this._upsertItem(rec, {
          item_id: ev.item_id,
          kind: 'assistant',
          created_at: env.ts,
          text: ev.text,
          streaming: false,
        })
      }
      if (!isSelected) {
        rec.unread += 1
        dirty.sidebar = true
      } else {
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'thought_delta') {
      const pos = rec.itemIndex.get(ev.item_id)
      if (pos !== undefined) {
        const cur = rec.items[pos]
        rec.items[pos] = {
          ...cur,
          text: (cur.text || '') + (ev.text || ''),
          streaming: true,
        }
      } else {
        this._upsertItem(rec, {
          item_id: ev.item_id,
          kind: 'thought',
          created_at: env.ts,
          text: ev.text || '',
          streaming: true,
        })
      }
      if (isSelected) {
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'tool_call') {
      this._upsertItem(rec, {
        item_id: ev.item_id,
        kind: 'tool',
        created_at: env.ts,
        tool: {
          tool_call_id: ev.tool_call_id,
          name: ev.name,
          title: ev.title,
          kind: ev.kind,
          status: ev.status,
          raw_input: ev.raw_input,
          raw_output: ev.raw_output,
          diffs: ev.diffs || [],
          locations: ev.locations || [],
          is_error: Boolean(ev.is_error),
        },
      })
      if (isSelected) {
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'plan_update') {
      rec.summary = {
        ...rec.summary,
        plan: ev.steps || [],
      }
      if (isSelected) {
        dirty.header = true
      }
      return dirty
    }

    if (etype === 'permission_requested' && ev.request) {
      /** @type {PermissionRequest} */ const req = ev.request
      const curPerms = (rec.summary.pending_permissions || []).filter((p) => p.permission_id !== req.permission_id)
      rec.summary = {
        ...rec.summary,
        pending_permissions: [...curPerms, req],
      }
      this._upsertItem(rec, {
        item_id: ev.item_id,
        kind: 'permission',
        created_at: env.ts,
        text: req.title,
        permission: req,
      })
      if (!isSelected) {
        rec.unread += 1
      }
      dirty.sidebar = true
      dirty.attention = true
      if (isSelected) {
        dirty.header = true
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'permission_resolved') {
      const pid = ev.permission_id
      rec.summary = {
        ...rec.summary,
        pending_permissions: (rec.summary.pending_permissions || []).filter((p) => p.permission_id !== pid),
      }
      for (let i = 0; i < rec.items.length; i += 1) {
        const it = rec.items[i]
        if (it.kind === 'permission' && it.permission && it.permission.permission_id === pid) {
          rec.items[i] = {
            ...it,
            permission_resolved: ev.allow ? 'allowed' : 'denied',
          }
          break
        }
      }
      dirty.sidebar = true
      dirty.attention = true
      if (isSelected) {
        dirty.header = true
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'usage_update' && ev.usage) {
      rec.summary = {
        ...rec.summary,
        usage: ev.usage,
        model: ev.usage.model || rec.summary.model,
      }
      if (isSelected) {
        dirty.header = true
      }
      return dirty
    }

    if (etype === 'screen_updated' && ev.screen) {
      rec.screen = ev.screen
      rec.summary = {
        ...rec.summary,
        has_screen: true,
      }
      if (isSelected) {
        dirty.terminal = true
        dirty.header = true
      }
      return dirty
    }

    if (etype === 'notice') {
      this._upsertItem(rec, {
        item_id: ev.item_id,
        kind: 'notice',
        created_at: env.ts,
        level: ev.level || 'info',
        text: ev.text || '',
      })
      if (isSelected) {
        dirty.transcript = true
      }
      return dirty
    }

    if (etype === 'turn_end') {
      if (!isSelected) {
        rec.unread += 1
        dirty.sidebar = true
      }
      return dirty
    }

    return dirty
  }
}
