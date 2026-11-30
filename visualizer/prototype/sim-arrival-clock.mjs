export const SIM_ARRIVAL_RATES=Object.freeze([1,2,3,4,5,6,7,8]);

// A detached SIM admits one synthetic arrival per interval and holds at most
// one real scheduled arrival for the next available animation cycle. Any
// further busy ticks are dropped. Does not touch work facts or the network.
export function createSimArrivalClock({offer,onChange=()=>{},setTimer=setTimeout,clearTimer=clearTimeout,rates=SIM_ARRIVAL_RATES}){
 let running=false,rate=1,timer=null,generation=0,waiting=false,skipped=false;
 function publish(){onChange({running,rate,waiting,skipped});}
 function unschedule(){++generation;if(timer!==null){clearTimer(timer);timer=null;}}
 function schedule(){
  const current=generation;
  if(running)timer=setTimer(()=>{
   if(!running||current!==generation)return;
   timer=null;tick();
  },60000/rate);
 }
 function tick(){
  skipped=waiting;
  if(!waiting)waiting=!offer();
  publish();schedule();
 }
 return {
  start(){if(running)return false;running=true;tick();return true;},
  stop(){if(!running)return false;running=false;waiting=false;skipped=false;unschedule();publish();return true;},
  ready(){
   if(!running||!waiting)return false;
   waiting=!offer();
   if(!waiting)skipped=false;
   publish();return !waiting;
  },
  clearWaiting(){
   if(!waiting)return false;
   waiting=false;skipped=false;publish();return true;
  },
  setRate(next){
   if(!rates.includes(next)||next===rate)return false;
   rate=next;unschedule();schedule();publish();return true;
  },
  running(){return running;}
 };
}
