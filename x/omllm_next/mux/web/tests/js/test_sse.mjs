// @ts-check


import {SseParser} from '../../resources/core/sse.mjs'

import {assertEq} from './runner.mjs'


////


/** @returns {void} */
export function runSseTests() {
  const p = new SseParser()
  const m1 = p.feed(': connected\n\nid: 1\nevent: mux\ndata: {"seq":1}\n\n')
  assertEq(m1.length, 1)
  assertEq(m1[0].id, '1')
  assertEq(m1[0].event, 'mux')
  assertEq(m1[0].data, '{"seq":1}')

  const m2 = p.feed('id: 2\ndata: line1\ndata: line2\n')
  assertEq(m2.length, 0)
  const m3 = p.feed('\n')
  assertEq(m3.length, 1)
  assertEq(m3[0].data, 'line1\nline2')
}
