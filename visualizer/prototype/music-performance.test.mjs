import test from 'node:test';
import assert from 'node:assert/strict';
import {OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
import {PERFORMANCE_ROUTINES,PERFORMANCE_ENTRANCES,PERFORMANCE_FORMATIONS,makePerformanceScore,samplePerformanceScore,createMusicPerformance} from './music-performance.mjs';

const clock=(beat,extra={})=>({trackId:'track',deckId:'one',genre:'boy-band',beat,position:beat*.5,bpm:120,confidence:.95,playing:true,...extra});
const context=(beat,extra={})=>({eligible:true,scope:'room-one',now:beat*500,...extra});
const options={routineId:'side-pocket',count:4,formation:'chevron',entrance:'split',synthetic:true};
const fixed=()=>.31;
test('six original scores have distinct gesture and floor sequences and bounded whole-phrase running times',()=>{
  const signatures=new Set();
  for(const [genre,routines] of Object.entries(PERFORMANCE_ROUTINES)){
    assert.equal(routines.length,3);
    for(const routineId of routines){
      const plan=makePerformanceScore(genre,{...options,routineId},fixed);
      const signature=[];
      for(let b=8;b<16;b+=.5){
        const a=samplePerformanceScore(plan,b).actors[0];
        signature.push([a.x,a.y,a.lean,a.headTilt,a.left.x,a.left.y,a.right.x,a.right.y]);
      }
      signatures.add(JSON.stringify(signature));
      for(const bpm of [48,72,90,100,120,145,180,240]){
        const score=makePerformanceScore(genre,{...options,routineId},fixed,bpm);
        const seconds=score.totalBeats*60/bpm;
        assert.ok(seconds>=15&&seconds<=30,`${routineId} ${bpm} BPM lasted ${seconds}s`);
        assert.equal(score.totalBeats%8,0);
        for(const p of ['entrance','transition','phrase','finale','exit']){
          assert.ok(Array.from({length:score.totalBeats},(_,b)=>samplePerformanceScore(score,b).phase).includes(p));
        }
      }
    }
  }
  assert.equal(signatures.size,6);
});
test('every count, entrance and formation preserves slot order and floor contact through each eight',()=>{
  for(const [genre,ids] of Object.entries(PERFORMANCE_ROUTINES)){
    for(const routineId of ids)for(const count of [2,3,4])for(const formation of PERFORMANCE_FORMATIONS)for(const entrance of PERFORMANCE_ENTRANCES){
      const plan=makePerformanceScore(genre,{routineId,count,formation,entrance},fixed);
      const start=samplePerformanceScore(plan,0),finish=samplePerformanceScore(plan,plan.totalBeats);
      for(const edge of [start,finish])assert.ok(edge.actors.every(a=>a.opacity===1&&(a.x<=-80||a.x>=1616)));
      assert.ok(start.actors.some(a=>a.walking)&&start.actors.some(a=>!a.walking));
      assert.equal(new Set(start.actors.map(a=>a.design+a.service)).size,count);
      let previous=null;
      for(let b=0;b<=plan.totalBeats;b+=.1){
        const frame=samplePerformanceScore(plan,b),actors=frame.actors;
        actors.forEach((a,i)=>{
          assert.equal(a.opacity,1,'travel never changes actor opacity');
          if(i)assert.ok(a.x-actors[i-1].x>50,`${routineId} ${formation} ${entrance} count ${count} at ${b}: slot overlap`);
          if(b>=8&&b<plan.totalBeats-8)assert.ok(Math.abs(a.y-OFFICE_AISLE_FLOOR_Y)<2.5,'standing mark misses the floor behind the countertop');
          if(a.walking){
            assert.equal(a.wheels,null);
            assert.ok(a.feet.some(f=>f.planted));
            for(const [j,f] of a.feet.entries()){
              assert.ok(f.worldY<=f.floorY+.00001);
              const prev=previous?.[i].feet[j];
              // Compare within the same authored stance. A very fast wing
              // crossing can contain multiple valid steps between samples.
              if(prev?.planted&&f.planted&&b>=9&&b<plan.totalBeats-8&&f.floorY===prev.floorY)
                assert.ok(Math.abs(f.worldX-prev.worldX)<.01);
            }
          }else{
            assert.equal(a.feet,null);
            assert.ok(a.wheels.every(Number.isFinite));
          }
        });
        previous=actors;
      }
      const marks=samplePerformanceScore(plan,9),switched=samplePerformanceScore(plan,21);
      assert.notEqual(marks.displayFormation,switched.displayFormation);
    }
  }
});
test('rolling bases steer on diagonal travel, reverse on return and keep both wheels stopped in the finale',()=>{
  const plan=makePerformanceScore('boy-band',{...options,routineId:'walk-up'},fixed);
  const roller=plan.actors.find(a=>!a.walking).slot;
  const wheel=b=>samplePerformanceScore(plan,b).actors[roller].wheels;
  assert.notDeepEqual(wheel(5),wheel(7));
  assert.notEqual(wheel(10)[0],wheel(10)[1]);
  assert.deepEqual(wheel(plan.totalBeats-8+.25),wheel(plan.totalBeats-8+1.5));
  const span=(a,b)=>wheel(b)[0]-wheel(a)[0];
  assert.ok(span(2,4)*span(plan.totalBeats-3,plan.totalBeats-1)<0);
});
test('the score follows actual unwrapped beats, requested holds and alternate shoulder impulses',()=>{
  const owner=createMusicPerformance({seed:32});
  assert.ok(owner.start(clock(.42),options));
  assert.equal(owner.snapshot().phase,'waiting');
  assert.equal(owner.step(clock(2),context(2)).scoreBeat,1);
  const left=owner.step(clock(11),context(11)),right=owner.step(clock(12),context(12));
  assert.equal(left.scoreBeat,10);
  assert.ok(left.groove.left>.9&&left.groove.right===0);
  assert.ok(right.groove.right>.9&&right.groove.left===0);
  const hold=owner.step(clock(12),context(12.4));
  assert.deepEqual(hold.actors,right.actors);
  assert.ok(owner.step(clock(17),context(17)).active);
  assert.equal(owner.step(clock(43),context(43)).reason,'finished');
  assert.deepEqual(owner.snapshot().actors,[]);
});
test('only qualified playback can start; source, scope, work or timeline changes relinquish all ownership',()=>{
  for(const overrides of [{playing:false},{confidence:.71},{position:NaN},{beat:NaN},{genre:'country'},{bpm:0}]){
    const e=createMusicPerformance({seed:5});
    assert.equal(e.start(clock(0,overrides),options),false);
    assert.equal(e.snapshot().active,false);
  }
  const faults=[
    [null,context(2),'playback'],[clock(2,{deckId:'two'}),context(2),'deck-change'],
    [clock(2,{trackId:'two'}),context(2),'deck-change'],[clock(2),context(2,{eligible:false,reason:'receiving'}),'receiving'],
    [clock(2),context(2,{scope:'other'}),'scope-change'],[clock(0),context(2),'playback-jump'],
    [clock(60),context(2),'playback-jump']
  ];
  for(const [p,c,reason] of faults){
    const e=createMusicPerformance({seed:5});assert.ok(e.start(clock(0),options));e.step(clock(1),context(1));
    const s=e.step(p,c);assert.equal(s.reason,reason);assert.equal(s.active,false);
    assert.deepEqual(s.groove,{left:0,right:0,accent:0});
    assert.equal(e.step(p,{...c,automatic:false}).active,false);
  }
});
test('automatic admission is seeded, bounded by time and plays each actual deck at most once',()=>{
  const run=()=>{
    const e=createMusicPerformance({seed:12345}),starts=[];
    let active=false;
    for(let b=0;b<760;b++){
      const deckId=b<200?'A':b<240?'B':'C';
      const s=e.step(clock(b,{deckId}),context(b));
      if(s.active&&!active)starts.push([b,s.deckId,s.routineId,s.count,s.formation,s.entrance]);
      active=s.active;
    }
    return starts;
  };
  const starts=run();
  assert.deepEqual(starts,run());
  assert.ok(starts.length>=2&&starts.length<=3);assert.equal(starts[0][1],'A');
  assert.ok(starts[0][0]>=13&&starts[0][0]<=29);
  assert.equal(new Set(starts.map(x=>x[1])).size,starts.length);
  assert.ok(starts.every((v,i)=>!i||v[0]-starts[i-1][0]>=180));
  assert.ok(starts.every((v,i)=>!i||v[2]!==starts[i-1][2]));
});
test('mounted actors and defs belong to one removable layer, retaining unrelated office fixtures on repeated starts',()=>{
  const doc={createElementNS:(_,type)=>new Element(type)};
  class Element{
    constructor(type){this.type=type;this.ownerDocument=doc;this.children=[];this.attrs={};this.parent=null;}
    get parentNode(){return this.parent;}
    append(n){n.remove();this.children.push(n);n.parent=this;}
    insertBefore(n,ref){n.remove();this.children.splice(this.children.indexOf(ref),0,n);n.parent=this;}
    querySelector(){return this.children.find(n=>n.attrs['data-life-layer']==='fixtures');}
    setAttribute(k,v){this.attrs[k]=String(v);}
    remove(){if(this.parent){this.parent.children=this.parent.children.filter(c=>c!==this);this.parent=null;}}
  }
  const original=globalThis.document;globalThis.document=doc;
  try{
    const parent=new Element('g'),fixture=new Element('g');fixture.setAttribute('data-life-layer','fixtures');parent.append(fixture);
    const e=createMusicPerformance({parent,seed:10});
    for(let pass=0;pass<4;pass++){
      const p=clock(0,{genre:'k-pop'}),cfg={...options,routineId:'switchframe',count:2+pass%3};
      assert.ok(e.start(p,cfg));e.step(clock(9,{genre:'k-pop'}),context(9));
      assert.equal(parent.children.length,2);
      const root=parent.children[0];assert.equal(parent.children[1],fixture);
      assert.equal(root.attrs['data-music-performance'],'switchframe');
      assert.equal(root.children.length,cfg.count);
      assert.equal(root.attrs['data-phase'],'phrase');
      assert.equal(new Set(root.children.map(n=>n.attrs['data-dance-slot'])).size,cfg.count);
      e.cancel('stop');assert.deepEqual(parent.children,[fixture]);assert.equal(e.snapshot().active,false);
    }
  }finally{if(original===undefined)delete globalThis.document;else globalThis.document=original;}
});
test('wide Workers leave four open rear-aisle windows throughout the dance figure',()=>{
  for(const character of ['atlas','aureus']){
    for(const formation of PERFORMANCE_FORMATIONS){
      const plan=makePerformanceScore('k-pop',{...options,character,formation,routineId:'switchframe'},fixed);
      for(let b=8;b<plan.totalBeats-8;b+=.25){
        const [outLeft,innerLeft,innerRight,outRight]=samplePerformanceScore(plan,b).actors;
        assert.ok(outLeft.x<125&&outRight.x>1350);
        assert.ok(innerLeft.x>=464&&innerLeft.x<=485);
        assert.ok(innerRight.x>=981&&innerRight.x<=1000);
      }
    }
  }
});


test('automatic boy-band dance waits for a full evidenced range on packaged track timing',()=>{
 const bpm=113.0128066,origin=.205127,ranges=[[30.47,42.55],[44.27,72.28]];
 for(let seed=1;seed<=24;seed++){
  const show=createMusicPerformance({seed});
  let first=null,finished=false;
  for(let t=0;t<74;t+=.1){
   const range=ranges.find(([a,b])=>t>=a&&t<b);
   const state=show.step(range?{playing:true,genre:'boy-band',deckId:'boy-band-deck',
    trackId:'almost-left-without-you',position:t,beat:(t-origin)*bpm/60,bpm,confidence:.765,
    beatsRemaining:(range[1]-t)*bpm/60}:null,{eligible:true,scope:'desk',now:t*1000});
   if(state.active)first??=t;
   if(state.reason==='finished')finished=true;
  }
  assert.ok(first>=44.27&&first<50.5,first);
  assert.equal(finished,true);
 }
});
