// @ts-check


////


/** @returns {void} */
export function assertOk(/** @type {unknown} */ cond, /** @type {string} */ msg = 'Assertion failed') {
  if (!cond) {
    throw new Error(msg)
  }
}


/** @returns {void} */
export function assertEq(/** @type {unknown} */ actual, /** @type {unknown} */ expected, /** @type {string} */ msg = '') {
  if (actual !== expected) {
    throw new Error(`${msg ? msg + ': ' : ''}expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`)
  }
}
