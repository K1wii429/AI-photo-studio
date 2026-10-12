import test from 'node:test'
import assert from 'node:assert/strict'
import { generationMode } from './generationMode.js'

test('证件照使用本地非模拟处理，其他场景保留用户选择的路线', () => {
  const routes = [{ value: 'cloud', mock: true }, { value: 'local', mock: true }]
  assert.deepEqual(generationMode('idphoto', 'cloud', routes), {
    route: 'local', label: '本地 · 证件照抠图合成', mock: false,
  })
  assert.deepEqual(generationMode('professional', 'cloud', routes), {
    route: 'cloud', label: '云端 · Qwen API', mock: true,
  })
})
