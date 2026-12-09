// @ts-check


import {runMarkdownTests} from './test_markdown.mjs'

import {runSseTests} from './test_sse.mjs'

import {runStoreTests} from './test_store.mjs'


////


runSseTests()
runMarkdownTests()
runStoreTests()
console.log('All omllm.mux JS tests passed.')
