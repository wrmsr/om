// @ts-check


import {
  renderMarkdownHtml,
  safeHref,
} from '../../resources/ui/markdown.mjs'

import {
  assertEq,
  assertOk,
} from './runner.mjs'


////


/** @returns {void} */
export function runMarkdownTests() {
  assertEq(safeHref('https://example.com/a'), 'https://example.com/a')
  assertEq(safeHref('javascript:alert(1)'), null)
  assertEq(safeHref('data:text/html,<script>'), null)

  const html = renderMarkdownHtml('Hello **world** and <script>alert(1)</script> [bad](javascript:x)')
  assertOk(html.includes('<strong>world</strong>'))
  assertOk(!html.includes('<script>alert(1)</script>'))
  assertOk(html.includes('&lt;script&gt;'))
  assertOk(!html.includes('javascript:x'))
}
