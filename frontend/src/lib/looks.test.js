import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { looks, slides, initialLook, createWith, lightPrompt, lightDirection } from './looks.js'

test('every slide and preset opens an editable prompt with a local image and no server template', () => {
  assert.equal(new Set(looks.map(p => p.id)).size, looks.length)
  assert.ok(slides.every(item => looks.includes(item)))
  for (const look of looks) {
    assert.ok(existsSync(new URL('../../public' + look.image, import.meta.url)))
    assert.ok(look.prompt.length)
    const target = createWith(look)
    assert.equal(target.path, '/studio')
    assert.equal(target.query.template, undefined)
    assert.equal(initialLook(target.query),look)
    assert.equal(initialLook({...target.query,template:'58'}),null)
    assert.equal(initialLook({...target.query,category:'idphoto'}),null)
  }
})

test('light controls become directions and bounded intensities, never arbitrary input', () => {
  const query = { gel:'ice', power:'75', x:'85', y:'20' }
  assert.match(lightPrompt(query), /右上方.*明亮.*月蓝/)
  assert.equal(lightDirection(50,50),'正前方')
  assert.equal(lightDirection(20,80),'左下方')
  for(const entry of [{power:'0'},{power:'101'},{y:['42']},{gel:'not-a-gel'},{x:'-1'},{x:'4.1'},{gel:''}]) {
    assert.equal(lightPrompt({...query,...entry}),'')
  }
})
