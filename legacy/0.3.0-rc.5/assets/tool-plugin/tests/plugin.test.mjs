import assert from 'node:assert/strict'
import test from 'node:test'
import { apply, Config } from '../lib/index.js'

// This small seam captures the real defineTool registration. It does not
// exercise Cordis mounting, dependency activation, HMR, or the policy pipeline.
function getTool(rawConfig) {
  const tools = []
  apply({ tools: { register: tool => tools.push(tool) } }, Config(rawConfig))
  assert.equal(tools.length, 1)
  return tools[0]
}

// The greet body does not access execution identity. A real registry execution
// must supply a complete ToolRunContext from the installed target version.
const exec = { signal: new AbortController().signal }

test('default configuration returns the canonical greeting and renders text', async () => {
  const tool = getTool({})
  const args = { name: 'Ada' }
  const value = await tool.execute(args, exec)
  assert.equal(value, 'Hello, Ada!')
  assert.deepEqual(tool.output.render(args, value), [{ type: 'text', text: value }])
})

test('configuration changes the greeting', async () => {
  assert.equal(await getTool({ greeting: '你好' }).execute({ name: 'Ada' }, exec), '你好, Ada!')
})

test('the real configuration schema rejects invalid input', () => {
  assert.throws(() => Config({ greeting: 42 }))
})

test('the real tool schema rejects missing and wrongly typed required name', async () => {
  const tool = getTool({})
  for (const args of [{}, { name: 42 }, { name: null }]) {
    await assert.rejects(() => tool.execute(args, exec))
  }
})

test('empty string is allowed by the requested string contract', async () => {
  assert.equal(await getTool({}).execute({ name: '' }, exec), 'Hello, !')
})
