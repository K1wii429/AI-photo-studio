import test from 'node:test'
import assert from 'node:assert/strict'
import { createCarousel } from './heroCarousel.js'

test('automatically cycles, manual selection resets interval, pause and dispose stop future changes', () => {
  let nextTimer=0; const jobs=new Map(); const changes=[];
  const carousel=createCarousel({count:3,onChange:i=>changes.push(i),setTimer:fn=>{const id=++nextTimer;jobs.set(id,fn);return id},clearTimer:id=>jobs.delete(id)});
  const tick=()=>{const [id,fn]=jobs.entries().next().value;jobs.delete(id);fn()};
  carousel.start();tick();tick();tick();assert.deepEqual(changes,[1,2,0]);
  carousel.select(2);assert.equal(jobs.size,1);tick();assert.equal(changes.at(-1),0);
  carousel.pause();assert.equal(jobs.size,0);carousel.resume();assert.equal(jobs.size,1);
  carousel.dispose();assert.equal(jobs.size,0);carousel.resume();assert.equal(jobs.size,0);
});

test('reduced-motion carousel supports manual selection without an automatic timer',()=>{
 let schedules=0,index=0;
 const c=createCarousel({count:3,auto:false,onChange:i=>index=i,setTimer:()=>schedules++});
 c.start();c.select(2);assert.equal(index,2);assert.equal(schedules,0);c.dispose();
});
