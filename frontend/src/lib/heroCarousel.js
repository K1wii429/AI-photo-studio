export function createCarousel({count,onChange,interval=6000,auto=true,setTimer=setTimeout,clearTimer=clearTimeout}){
 let index=0,timer=null,paused=false,disposed=false;
 function clear(){if(timer!==null)clearTimer(timer);timer=null}
 function schedule(){clear();if(auto&&!paused&&!disposed)timer=setTimer(()=>{index=(index+1)%count;onChange(index);schedule()},interval)}
 return {start:schedule,select(next){if(disposed)return;if(!Number.isInteger(next)||next<0||next>=count)throw new RangeError('Invalid carousel index');index=next;onChange(index);schedule()},pause(){paused=true;clear()},resume(){paused=false;schedule()},dispose(){disposed=true;clear()}}
}
