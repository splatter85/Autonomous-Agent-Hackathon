import {OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
// Each ordinary deck gets one score. Story decisions are made once at admission.
export const PERFORMANCE_VARIATIONS=Object.freeze([
  'plain','late-arrival','wrong-count','solo','bell-investigate','bell-interrupt','bell-join','worker-answer'
]);
export const PERFORMANCE_STYLES=Object.freeze(['together','cascade']);
const features=[
  {id:'late-arrival',weight:7,minutes:6,gap:3},
  {id:'wrong-count',weight:6,minutes:8,gap:4},
  {id:'solo',weight:5,minutes:8,gap:4},
  {id:'bell-investigate',weight:3,minutes:12,gap:6},
  {id:'bell-interrupt',weight:2,minutes:18,gap:8},
  {id:'bell-join',weight:.65,minutes:30,gap:14},
  {id:'worker-answer',weight:5,minutes:8,gap:4}
];
const looks={'boy-band':['amber-arc','rose-fan','velvet-mist'],'k-pop':['prism-cross','relay-blades','neon-tide']};
export const isBell=id=>typeof id==='string'&&id.startsWith('bell-');
const clamp=x=>Math.max(0,Math.min(1,x));
const ease=x=>{x=clamp(x);return x*x*(3-2*x);};
const ramp=(b,start,end)=>ease((b-start)/(end-start));
const window=(b,a,c,d,e)=>ramp(b,a,c)*(1-ramp(b,d,e));
function weighted(entries,random){
  let value=random()*entries.reduce((sum,e)=>sum+e.weight,0);
  for(const e of entries){value-=e.weight;if(value<0)return e.id;}
  return entries.at(-1).id;
}
// The foreground desk lip is traced by scene.js DESK_PATH. It is not the floor. Interpolate through
// the intake and dispatch bodies, which already occlude this part of the aisle.
export function performanceRearLip(x){
  if(x<126)return 544-15*clamp(x/126);
  if(x<451)return 529+clamp((x-126)/325);
  if(x<1039)return 530;
  if(x<1301)return 530+3*clamp((x-1039)/262);
  if(x<1455)return 533-2*clamp((x-1301)/154);
  return 531+11*clamp((x-1455)/81);
}
export function performanceSeed(value){
  if(Number.isFinite(value))return value>>>0;
  let hash=2166136261;
  for(const c of String(value)){hash^=c.charCodeAt(0);hash=Math.imul(hash,16777619);}
  return hash>>>0;
}

export function createVariationPolicy(){
  const recent=[],lastById=new Map(),lastLook=new Map();
  let ordinal=0,lastFeature=null,lastBell=null;
  function select({genre,bpm,now},random){
    const n=ordinal+1,reasons={};
    function blocked(feature){
      if(bpm>176||bpm<68)return 'tempo-readability';
      if(isBell(feature.id)&&bpm>148)return 'bell-tempo';
      if(feature.id==='bell-join'&&n<7)return 'rare-introduction';
      if(lastFeature&&(now-lastFeature.now<240000||n-lastFeature.n<3))return 'feature-spacing';
      if(recent.slice(-7).filter(row=>row.id!=='plain').length>=3)return 'rolling-feature-budget';
      if(isBell(feature.id)&&lastBell&&(now-lastBell.now<600000||n-lastBell.n<5))return 'bell-family-cooldown';
      const previous=lastById.get(feature.id);
      if(previous&&(now-previous.now<feature.minutes*60000||n-previous.n<feature.gap))return 'story-cooldown';
      if(recent.slice(-2).some(row=>row.id===feature.id))return 'recent-story';
      return null;
    }
    const choices=[{id:'plain',weight:73}];
    for(const feature of features){
      const reason=blocked(feature);
      if(reason)reasons[feature.id]=reason;else choices.push(feature);
    }
    const variation=weighted(choices,random),palette=looks[genre]??[];
    const candidates=[{id:'none',weight:variation==='plain'?76:86}];
    for(const [i,id] of palette.entries()){
      const prior=lastLook.get(id),dense=i===2;
      if(dense&&(variation!=='plain'||bpm>160)||isBell(variation)&&i>0){
        reasons[id]='event-compatibility';continue;
      }
      if(prior&&(now-prior.now<(dense?720000:180000)||n-prior.n<(dense?5:2))){
        reasons[id]='look-cooldown';continue;
      }
      if(dense&&recent.slice(-4).some(row=>row.dense)){reasons[id]='haze-spacing';continue;}
      candidates.push({id,weight:[13,8,3][i]});
    }
    const effects=weighted(candidates,random);
    const staged=variation==='plain'&&!recent.at(-1)?.staged;
    const entryStyle=staged&&random()<.25?'cascade':'together';
    const exitStyle=staged&&entryStyle==='together'&&random()<.25?'cascade':'together';
    return {variation,effects,entryStyle,exitStyle,policy:{ordinal:n,reasons}};
  }
  function record(decision,now){
    const {variation:id,effects}=decision,row={id,now,n:++ordinal};
    if(id!=='plain'){lastFeature=row;lastById.set(id,row);if(isBell(id))lastBell=row;}
    if(effects!=='none')lastLook.set(effects,row);
    recent.push({...row,dense:effects==='velvet-mist'||effects==='neon-tide',
      staged:decision.entryStyle==='cascade'||decision.exitStyle==='cascade'});
    if(recent.length>8)recent.shift();
  }
  return {select,record};
}

// Keep each actor on its compiled support path. Separate progress by wing
// rank so the front actor never waits in the rear actor's path.
export function routeBeat(plan,actor,b){
  const end=plan.totalBeats,exit=end-6;
  if(b<12){
    const late=plan.variation==='late-arrival'&&actor.slot===plan.leadSlot;
    const delay=late?3.8:plan.entryStyle==='cascade'?actor.entryRank*.68:0;
    if(delay>0&&(late||b<8)){
      const arrival=late?10.8:8;
      if(b<=delay)return 0;
      if(b<arrival)return (b-delay)*8/(arrival-delay);
      if(b<12)return 8+(b-arrival)*4/(12-arrival);
    }
  }
  if(plan.variation==='wrong-count'&&actor.slot===plan.leadSlot&&b>=8&&b<14){
    // Arrive at a real planted mark half a count early, notice the neighbor,
    // then take the missing steps before the shared recovery hit.
    if(b<8.5)return 8+(b-8)*2;
    if(b<9.5)return b+.5;
    if(b<11.5)return 10;
    return 10+(b-11.5)*4/2.5;
  }
  if(plan.variation==='bell-interrupt'&&b>=11&&b<15){
    if(b<13)return 11;
    return 11+(b-13)*2;
  }
  if(b>=exit&&plan.exitStyle==='cascade'){
    const delay=actor.exitRank*.55;
    return exit+6*clamp((b-exit-delay)/(6-delay));
  }
  return b;
}
export function configureStory(plan,random){
  const fromLeft=slot=>plan.entrance==='left'||plan.entrance==='split'&&slot<Math.ceil(plan.count/2);
  const left=plan.actors.filter(a=>fromLeft(a.slot)).length;
  for(const actor of plan.actors){
    const i=actor.slot;
    actor.entryRank=fromLeft(i)?left-1-i:i-left;
    actor.exitRank=fromLeft(i)?i:plan.count-1-i;
  }
  // Delay the trailing actor in one of the actual entrance wings.
  const outside=plan.entrance==='left'?[0]:plan.entrance==='right'?[plan.count-1]:[0,plan.count-1];
  const pool=plan.variation==='late-arrival'?outside:plan.actors.map(a=>a.slot);
  plan.leadSlot=pool[Math.min(pool.length-1,Math.floor(random()*pool.length))];
  const lead=plan.leadSlot;
  plan.partnerSlot=plan.count===1?null:lead===0?1:lead===plan.count-1?lead-1:lead+(random()<.5?-1:1);
  if(plan.variation==='wrong-count'){
    // Reserve the visible floor beyond the dispatch foot for the mistaken dancer
    // and its witness. Keep the seeded character pair and the wing path for each slot.
    const pair=plan.actors.filter(a=>a.slot===lead||a.slot===plan.partnerSlot);
    const ensemble=plan.actors.filter(a=>!pair.includes(a));
    const ordered=[...ensemble,...pair];
    plan.leadSlot=ordered.indexOf(plan.actors[lead]);
    plan.partnerSlot=ordered.indexOf(plan.actors[plan.partnerSlot]);
    plan.actors=plan.actors.map((lane,index)=>{
      const {design,service,walking,span}=ordered[index];
      return {...lane,design,service,walking,span};
    });
    plan.stations.splice(-2,2,1380,1463);
  }
  // The exposed far-right aisle clears the opaque dispatch mouth and both wide Worker arms.
  // Bell can point left toward the adjacent colleague without crossing their settled mark.
  plan.bellMark=1468;
}
const profiles={
  lark:['diagonal','draw','point','present'],
  pip:['flick','fold','frame','open'],
  spool:['hinge','stack','turn','blade'],
  service:['corner','lock','scoop','crown']
};
export function storyGestureKeys(plan,actor){
  const id=plan.variation,lead=actor.slot===plan.leadSlot,partner=actor.slot===plan.partnerSlot;
  const [call,fold,answer,hit]=profiles[actor.service?'service':actor.design];
  const aimSlot=lead?plan.partnerSlot:plan.leadSlot;
  const flip=aimSlot===null?plan.stations[actor.slot]>768:aimSlot<actor.slot;
  const run=(from,to,keys)=>({from,to,keys:keys.map(([beat,name])=>[beat,name,flip])});
  if(id==='late-arrival'){
    if(lead)return run(8,14,[[8,fold],[9,call],[10.5,'present'],[11.5,fold],[12,hit],[13,answer]]);
    if(partner)return run(8,14,[[8,call],[9,answer],[10.5,'point'],[11.5,'neutral'],[12,hit],[13,answer]]);
  }
  if(id==='wrong-count'){
    if(lead)return run(8,16,[[8,fold],[8.5,'tall'],[9.5,'tall'],[10,'caught'],[11,'caught'],[11.5,fold],[12.5,answer],[13,'neutral'],[14,hit],[15,'present']]);
    if(partner)return run(8,16,[[8,call],[9,fold],[10,'question'],[11,'question'],[12,'point'],[13,'neutral'],[14,hit],[15,'present']]);
  }
  if(id==='solo')return run(8,16,[[8,fold],[9,call],[9.5,'open'],[10,'tall'],[11,fold],[12,answer],[13,'diagonal'],[14,hit],[15,'present']]);
  if(id==='worker-answer')return run(8,16,[[8,call],[9,'point'],[10,'present'],[11,fold],[12,answer],[13,'present'],[14,'lock'],[15,'neutral']]);
  if(isBell(id)){
    if(id==='bell-interrupt')return run(9,16,[[9,call],[10,fold],[11,'caught'],[12,'caught'],[13,'caught'],[14,answer],[15,'present']]);
    if(id==='bell-join')return run(9,16,[[9,'question'],[10,'neutral'],[11,'draw'],[12,'sway'],[13,'draw'],[14,'sway'],[15,'present']]);
    if(lead||partner)return run(9,15,[[9,call],[10,'question'],[11,'question'],[12,fold],[13,answer],[14,'present']]);
  }
  return null;
}
const schedules={
  'late-arrival':[[0,'missing'],[3.8,'rush'],[8.5,'notice'],[10.8,'catch'],[12,'rejoin'],[14,'resolved']],
  'wrong-count':[[7,'prepare'],[8.5,'mistake'],[10,'notice'],[11.5,'hold'],[12.5,'recover'],[14,'rejoin'],[16,'resolved']],
  solo:[[6,'set-up'],[8,'spotlight'],[10,'solo-hit'],[12,'answer'],[14,'button'],[16,'resolved']],
  'worker-answer':[[7,'prepare'],[8,'offer'],[10,'worker-left'],[12,'worker-right'],[14,'together'],[16,'resolved']],
  'bell-investigate':[[6,'approach'],[9,'inspect'],[11,'notice'],[13,'release'],[14,'depart'],[18,'resolved']],
  'bell-interrupt':[[6,'approach'],[9,'inspect'],[11,'interrupt'],[13,'release'],[14,'depart'],[18,'resolved']],
  'bell-join':[[6,'approach'],[9,'inspect'],[11,'join'],[13,'answer'],[14,'depart'],[18,'resolved']]
};
export function storyEvent(plan,b){
  const schedule=schedules[plan.variation];
  if(!schedule)return null;
  let phase='prelude';
  for(const [beat,name] of schedule){if(b<beat)break;phase=name;}
  return {id:plan.variation,phase,leadSlot:plan.leadSlot,partnerSlot:plan.partnerSlot};
}
export function storyGaze(plan,actor,b){
  const {variation:id,leadSlot,partnerSlot}=plan,lead=actor.slot===leadSlot,partner=actor.slot===partnerSlot;
  if(!lead&&!partner&&!isBell(id)&&id!=='worker-answer')return 0;
  const target=isBell(id)?plan.bellMark:id==='worker-answer'||partnerSlot===null?768:plan.stations[lead?partnerSlot:leadSlot];
  const direction=Math.sign(target-plan.stations[actor.slot]);
  const profile=actor.design==='pip'?1:actor.design==='lark'?.84:actor.service?.89:.70;
  const envelope=id==='late-arrival'?window(b,5,7,10.5,12):id==='wrong-count'?window(b,9.3,10.1,12.7,14):
    isBell(id)?window(b,8.3,9.9,13.5,15):id==='worker-answer'?window(b,7.5,8.8,13.7,15):id==='solo'?window(b,8,9,12,14):0;
  // The partner looks toward the late performer's wing while it is still empty.
  return direction*profile*envelope;
}
export function sampleStoryBell(plan,b){
  if(!isBell(plan.variation))return null;
  const start=1625,end=plan.bellMark,approach=ramp(b,6.8,9.5),leave=ramp(b,14.7,18);
  const join=plan.variation==='bell-join'?window(b,10.5,11,13.6,14.5):0;
  const interrupt=plan.variation==='bell-interrupt'?window(b,10,11,12.8,13.8):0;
  const survey=window(b,8,9.7,13.8,15);
  const swing=join*Math.cos(Math.PI*(b-11));
  const x=start+(end-start)*approach+(start-end)*leave+7*swing;
  return {visible:b>6.8&&b<18,x,y:OFFICE_AISLE_FLOOR_Y,scale:.70,travel:x-start,
    point:.33*survey+.67*interrupt+.32*join*(1+swing)*.5,reprimand:.74*interrupt,
    look:-survey*(join?.34:1),tilt:-5*survey+6*swing,lean:5*swing,step:swing};
}
export function sampleWorkerCue(plan,b){
  if(plan.variation!=='worker-answer')return null;
  const side=b<12?'left':'right';
  const amount=b<12?window(b,9.5,10,10.7,11.6):window(b,11.999,12.3,12.8,13.7);
  return amount>0?{phase:'answer',side,amount}:null;
}
