// @ts-check


import {MuxStore} from '../../resources/core/store.mjs'

import {assertEq} from './runner.mjs'


////


/** @returns {void} */
export function runStoreTests() {
  const store = new MuxStore()
  store.applySnapshot({
    last_seq: 1,
    presets: [],
    sessions: [
      {
        session_id: 's1',
        name: 'claude-1',
        spec: {name: 'claude-1', harness: 'claude', driver_kind: 'acp', cwd: '/work'},
        state: 'idle',
        created_at: 1,
        updated_at: 1,
        last_activity_at: 1,
        pending_permissions: [],
      },
      {
        session_id: 's2',
        name: 'codex-2',
        spec: {name: 'codex-2', harness: 'codex', driver_kind: 'tmux', cwd: '/work'},
        state: 'busy',
        created_at: 2,
        updated_at: 2,
        last_activity_at: 2,
        pending_permissions: [],
      },
    ],
  })

  assertEq(store.selectedId, 's1')
  assertEq(store.filteredSessions().length, 2)

  store.applyEnvelope({seq: 2, ts: 10, session_id: 's2', event: {type: 'assistant_start', item_id: 'a1'}})
  store.applyEnvelope({seq: 3, ts: 11, session_id: 's2', event: {type: 'assistant_delta', item_id: 'a1', text: 'Hi '}})
  store.applyEnvelope({seq: 4, ts: 12, session_id: 's2', event: {type: 'assistant_delta', item_id: 'a1', text: 'there'}})
  store.applyEnvelope({seq: 5, ts: 13, session_id: 's2', event: {type: 'assistant_end', item_id: 'a1'}})

  const rec2 = store.sessions.get('s2')
  if (!rec2) {
    throw new Error('Expected session s2')
  }
  assertEq(rec2.items.length, 1)
  assertEq(rec2.items[0].text, 'Hi there')
  assertEq(rec2.unread, 1)

  store.applyEnvelope({
    seq: 6,
    ts: 14,
    session_id: 's2',
    event: {
      type: 'permission_requested',
      item_id: 'p1',
      request: {permission_id: 'perm-1', session_id: 's2', title: 'Run pytest', options: []},
    },
  })
  assertEq(store.allPendingPermissions().length, 1)
  store.filterMode = 'attention'
  assertEq(store.filteredSessions().length, 1)
  assertEq(store.filteredSessions()[0].summary.session_id, 's2')

  store.select('s2')
  assertEq(rec2.unread, 0)

  store.applyEnvelope({
    seq: 7,
    ts: 15,
    session_id: 's2',
    event: {type: 'permission_resolved', permission_id: 'perm-1', allow: true, source: 'web'},
  })
  assertEq(store.allPendingPermissions().length, 0)
}
