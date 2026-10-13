import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'

test('undo redo branch reset and no shared mutable state', async () => {
  assert.ok(existsSync(new URL('./editHistory.js', import.meta.url)), '编辑历史尚未实现')
  const { createHistory } = await import('./editHistory.js')
  const h = createHistory({ brightness: 1, contrast: 1, beauty: 0 })
  h.apply({ brightness: 1.2, contrast: 1, beauty: 0 })
  h.apply({ brightness: 1.2, contrast: 1.3, beauty: 0 })
  assert.equal(h.undo().contrast, 1)
  assert.equal(h.redo().contrast, 1.3)
  h.undo()
  h.apply({ brightness: 0.8, contrast: 1, beauty: 0.2 })
  assert.equal(h.canRedo, false)
  h.undo(); h.undo()
  assert.equal(h.value.brightness, 1)
  assert.equal(h.canUndo, false)
  const value = h.value
  value.brightness = 9
  assert.equal(h.value.brightness, 1)
})
