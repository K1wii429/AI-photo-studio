import test from 'node:test'
import assert from 'node:assert/strict'
import {createCameraSession} from './cameraSession.js'

const deferred = () => {let resolve; const promise = new Promise(done => {resolve = done}); return {promise,resolve}}
function stream() {const track = {stopped:false,stop(){this.stopped=true}};return {track,getTracks:()=>[track]}}

test('closing during camera permission stops late stream', async () => {
 const result=deferred(), media=stream(), camera=createCameraSession(()=>result.promise)
 const opening=camera.open(); camera.stop(); result.resolve(media)
 assert.equal(await opening,null);assert.equal(media.track.stopped,true)
})
test('latest camera open owns stream, previous request cannot replace it', async () => {
 const first=deferred(),second=deferred();let calls=0
 const camera=createCameraSession(()=>++calls===1?first.promise:second.promise)
 const a=camera.open(), b=camera.open(), streamA=stream(), streamB=stream()
 second.resolve(streamB);assert.equal(await b,streamB)
 first.resolve(streamA);assert.equal(await a,null);assert.equal(streamA.track.stopped,true)
 assert.equal(streamB.track.stopped,false);camera.stop();assert.equal(streamB.track.stopped,true)
})
