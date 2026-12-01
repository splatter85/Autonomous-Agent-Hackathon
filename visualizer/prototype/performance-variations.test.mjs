import test from 'node:test';
import assert from 'node:assert/strict';
import {createMusicPerformance,makePerformanceScore,samplePerformanceScore} from './music-performance.mjs';
import {OFFICE_AISLE_FLOOR_Y} from './background-colleagues.mjs';
import {createVariationPolicy,PERFORMANCE_VARIATIONS,performanceRearLip,routeBeat} from './performance-variations.mjs';

function rng(seed){
  return ()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
}
const playback=(beat,fields={})=>({playing:true,trackId:'song',deckId:'deck',genre:'boy-band',beat,
  position:beat/2,bpm:120,confidence:.97,...fields});
const score=(variation,options={},seed=43)=>makePerformanceScore('boy-band',{variation,routineId:'side-pocket',
  count:4,entrance:'split',formation:'line',...options},rng(seed));
const sample=(plan,b)=>samplePerformanceScore(plan,b);
const support=a=>[a.x,a.y,a.wheels,a.feet];

test('ordinary weighted admission gives every feature a bounded share, rest and cooldown in 6000 eligible occurrences',()=>{
  function simulate(seed){
    const policy=createVariationPolicy(),random=rng(seed),rows=[];
    for(let i=0;i<6000;i++){
      const now=i*140000,genre=i%2?'k-pop':'boy-band';
      const decision=policy.select({now,genre,bpm:120},random);
      policy.record(decision,now);rows.push(decision);
    }
    return rows;
  }
  const rows=simulate(37),counts=Object.fromEntries(PERFORMANCE_VARIATIONS.map(id=>[id,0]));
  let clean=0,lastFeature=-100,lastBell=-100;
  for(const [i,row] of rows.entries()){
    counts[row.variation]++;
    if(row.variation==='plain'&&row.effects==='none')clean++;
    if(row.variation!=='plain'){
      assert.ok(i-lastFeature>=3);
      assert.ok(rows.slice(Math.max(0,i-7),i+1).filter(r=>r.variation!=='plain').length<=3);
      lastFeature=i;
    }
    if(row.variation.startsWith('bell-')){
      assert.ok(i-lastBell>=5);lastBell=i;
      assert.ok(!['rose-fan','relay-blades','velvet-mist','neon-tide'].includes(row.effects));
    }
    if(['velvet-mist','neon-tide'].includes(row.effects)){
      assert.equal(row.variation,'plain');
      assert.ok(!rows.slice(Math.max(0,i-4),i).some(r=>['velvet-mist','neon-tide'].includes(r.effects)));
    }
    assert.equal(row.policy.ordinal,i+1);
  }
  assert.ok(clean>rows.length*.55);
  assert.ok(counts.plain>rows.length*.65);
  assert.ok(Object.values(counts).every(count=>count>0));
  assert.ok(counts['bell-join']<counts['bell-interrupt']&&counts['bell-interrupt']<counts['bell-investigate']);
  assert.deepEqual(rows.slice(0,60),simulate(37).slice(0,60));
});

test('policy reports actual elapsed and occurrence gates; short tempos and loud looks suppress inappropriate combinations',()=>{
  const policy=createVariationPolicy(),pick=(now,bpm=120)=>policy.select({now,bpm,genre:'boy-band'},()=>.99);
  const note=(variation,now)=>policy.record({variation,effects:'none',entryStyle:'together',exitStyle:'together'},now);
  assert.equal(pick(0).policy.reasons['bell-join'],'rare-introduction');
  note('wrong-count',0);
  note('plain',1000);note('plain',2000);
  assert.equal(pick(2000).policy.reasons['wrong-count'],'feature-spacing');
  assert.equal(pick(240001).policy.reasons['wrong-count'],'story-cooldown');
  note('plain',240002);note('plain',240003);
  assert.equal(pick(600000).policy.reasons['wrong-count'],undefined);
  assert.equal(pick(600000,180).variation,'plain');
  assert.equal(pick(600000,60).policy.reasons['late-arrival'],'tempo-readability');
  assert.equal(pick(600000,155).policy.reasons['bell-interrupt'],'bell-tempo');
});

test('every authored route keeps monotonically ordered floor lanes, walker support and signed wheel travel',()=>{
  for(const variation of PERFORMANCE_VARIATIONS)for(const entrance of ['left','right','split']){
    for(const character of ['pixel','atlas'])for(const count of [2,3,4]){
      const plan=score(variation,{entrance,character,count,entryStyle:'cascade',exitStyle:'cascade'});
      let last=null,lastRoute=null;
      for(let k=0;k<=plan.totalBeats*12;k++){
        const beat=k/12,actors=sample(plan,beat).actors;
        const route=plan.actors.map(actor=>routeBeat(plan,actor,beat));
        for(let i=0;i<actors.length;i++){
          const a=actors[i],prior=last?.[i];
          if(i)assert.ok(a.x-actors[i-1].x>45,`${variation} ${entrance} ${character} ${count} at ${beat}: lane gap ${a.x-actors[i-1].x}`);
          const visible=a.x>=0&&a.x<=1536;
          if(visible){
            const lip=performanceRearLip(a.x);
            assert.ok(a.y>lip+4&&Math.abs(a.y-OFFICE_AISLE_FLOOR_Y)<3,`${variation}: foot on wall trim instead of rear floor at ${a.x}, ${a.y}`);
          }
          if(lastRoute)assert.ok(route[i]>=lastRoute[i],`${variation}: local travel reversed at ${beat}`);
          if(!a.walking){assert.ok(a.wheels.every(Number.isFinite));continue;}
          assert.ok(a.feet.some(f=>f.planted));
          for(const [side,f] of a.feet.entries()){
            assert.ok(f.worldY<=f.floorY+.00001);
            // At fast wing crossings a whole swing can occur between samples.
            // Only compare points belonging to the same continuous support interval.
            const sameStride=lastRoute&&!plan.actors[i].path.some(key=>key.beat>lastRoute[i]&&key.beat<=route[i]);
            if(sameStride&&prior?.feet[side].planted&&f.planted){
              assert.ok(Math.hypot(f.worldX-prior.feet[side].worldX,f.worldY-prior.feet[side].worldY)<.001,
                `${variation}: planted shoe drift at ${beat}`);
            }
          }
        }
        last=actors;lastRoute=route;
      }
      const lastFrame=sample(plan,plan.totalBeats);
      assert.ok(lastFrame.actors.every(a=>a.opacity===1&&(a.x<=-80||a.x>=1616)));
    }
  }
});

test('late performer waits offstage then reaches its mark; wrong count changes the actual support phase and regains sync',()=>{
  const late=score('late-arrival'),lead=late.leadSlot;
  assert.deepEqual(support(sample(late,0).actors[lead]),support(sample(late,3.7).actors[lead]));
  assert.ok(sample(late,3.7).actors.some((a,i)=>i!==lead&&a.opacity>.9));
  assert.equal(routeBeat(late,late.actors[lead],10.8),8);
  assert.equal(sample(late,12).event.phase,'rejoin');
  const wrong=score('wrong-count'),slot=wrong.leadSlot,peer=wrong.partnerSlot;
  for(let beat=8;beat<=16;beat+=.25){
    const frame=sample(wrong,beat);
    assert.ok([slot,peer].every(i=>frame.actors[i].x>1340&&frame.actors[i].x<1495),
      'the mistake and responding performer must clear the dispatch foot');
  }
  assert.equal(routeBeat(wrong,wrong.actors[slot],9),9.5);
  assert.equal(routeBeat(wrong,wrong.actors[peer],9),9);
  assert.deepEqual(support(sample(wrong,10).actors[slot]),support(sample(wrong,11.4).actors[slot]));
  assert.ok(sample(wrong,11).actors[slot].gaze*sample(wrong,11).actors[peer].gaze<0);
  assert.equal(routeBeat(wrong,wrong.actors[slot],14),14);
  assert.equal(sample(wrong,14).event.phase,'rejoin');
});

test('foreground desk mask retains the photographed rear edge, independent of foot positions',()=>{
  // Decoded 1536 x 1000 UI frames place the 1536 x 865 SVG at y=67.5.
  // Measured unoccupied frame edges, independent of the route projection.
  for(const [x,edge] of [[475,597.5],[980,597.5],[1380,599.5],[1430,598.8],[1468,600.3],[1500,604.6]]){
    assert.ok(Math.abs(67.5+performanceRearLip(x)-edge)<1.2);
  }
});
test('true solos occupy a single readable flank for all Workers, independent of the prior Studio take',()=>{
  for(const character of ['pixel','nexus','atlas','aureus']){
    const kinds=new Set();
    for(let seed=1;seed<=70;seed++){
      const plan=score('solo',{character},seed);
      assert.equal(plan.count,1);
      assert.equal(plan.actors.length,1);
      assert.ok([1400,1430].includes(plan.stations[0]));
      for(let beat=8;beat<=16;beat+=.25){
        const actor=sample(plan,beat).actors[0];
        assert.ok(actor.x-42>1325&&actor.x+42<1515,'solo leaves the clear rear aisle');
      }
      kinds.add(plan.actors[0].design+plan.actors[0].service);
      assert.ok(Number.isFinite(sample(plan,12.4).actors[0].x));
    }
    assert.equal(kinds.size,4);
  }
  const owner=createMusicPerformance({seed:843}),p=playback(0);
  const take={seed:'audit:0.431:second',synthetic:true,variation:'solo',room:'workshop'};
  owner.start(p,take);const original=owner.step(playback(10),{eligible:true,automatic:false});
  owner.start(p,{synthetic:true,variation:'wrong-count'});
  owner.start(p,take);assert.deepEqual(owner.step(playback(10),{eligible:true,automatic:false}),original);
});

test('Bell watches, stops the ensemble on planted supports, or joins with rolling accents; Worker cues are alternating and bounded',()=>{
  const peek=score('bell-investigate'),stop=score('bell-interrupt'),join=score('bell-join');
  assert.equal(sample(peek,5).bell.visible,false);
  const stopFrame=sample(peek,11),bell=stopFrame.bell,companion=stopFrame.actors.at(-1);
  assert.ok(Math.abs(bell.y-OFFICE_AISLE_FLOOR_Y)<.001);
  assert.ok(Math.abs(companion.y-OFFICE_AISLE_FLOOR_Y)<2.5);
  assert.ok(sample(peek,10).bell.visible&&sample(peek,11).bell.look<0);
  assert.equal(sample(peek,11).bell.reprimand,0);
  assert.ok(sample(stop,11.7).bell.reprimand>.7);
  assert.deepEqual(sample(stop,11.2).actors.map(support),sample(stop,12.7).actors.map(support));
  assert.ok(sample(join,11.2).bell.step*sample(join,12.2).bell.step<0);
  assert.equal(sample(join,18).bell.visible,false);
  assert.equal(sample(peek,12).workerCue,null);
  const worker=score('worker-answer');
  assert.equal(sample(worker,8).workerCue,null);
  assert.equal(sample(worker,10.2).workerCue.side,'left');
  assert.equal(sample(worker,12.6).workerCue.side,'right');
  for(let b=0;b<40;b+=.02){const cue=sample(worker,b).workerCue;if(cue)assert.ok(cue.amount>0&&cue.amount<=1);}
});

test('deck changes or real work drop every narrative/effect/cue and a held media beat holds every pose',()=>{
  for(const variation of PERFORMANCE_VARIATIONS){
    for(const interrupt of ['work','deck','scope','confidence']){
      const owner=createMusicPerformance({seed:898});
      const options={variation,effects:'amber-arc',synthetic:true,seed:'audit:9',scope:'one'};
      assert.ok(owner.start(playback(0),options));
      const context={eligible:true,scope:'one',automatic:false};
      const frame=owner.step(playback(12.3),context);
      assert.deepEqual(owner.step(playback(12.3),context),frame);
      const fields=interrupt==='deck'?{deckId:'new'}:interrupt==='confidence'?{confidence:.3}:{};
      const result=owner.step(playback(12.31,fields),{...context,
        eligible:interrupt!=='work',scope:interrupt==='scope'?'two':'one'});
      assert.equal(result.active,false);
      assert.deepEqual(result.actors,[]);
      for(const field of ['event','bell','workerCue','effects'])assert.equal(result[field],null);
    }
  }
});

test('mounted Bell, both haze depths and colleagues share a removable stage with no surviving paint on cancel',()=>{
  class Node {
    constructor(){this.ownerDocument=doc;this.children=[];this.attrs={};this.parentNode=null;}
    append(n){n.remove();this.children.push(n);n.parentNode=this;}
    insertBefore(n,reference){n.remove();this.children.splice(this.children.indexOf(reference),0,n);n.parentNode=this;}
    remove(){if(this.parentNode){const siblings=this.parentNode.children;siblings.splice(siblings.indexOf(this),1);this.parentNode=null;}}
    querySelector(){return this.children.find(n=>n.attrs['data-life-layer']==='fixtures')??null;}
    setAttribute(k,v){this.attrs[k]=String(v);}
    removeAttribute(k){delete this.attrs[k];}
  }
  const doc={createElementNS:()=>new Node()},original=globalThis.document;
  globalThis.document=doc;
  try{
    const office=new Node(),fixture=new Node();fixture.setAttribute('data-life-layer','fixtures');office.append(fixture);
    const owner=createMusicPerformance({parent:office,seed:23}),p=playback(0,{genre:'k-pop'});
    assert.equal(owner.start(p,{synthetic:true,variation:'unexpected'}),false);
    assert.equal(owner.start(p,{synthetic:true,effects:'amber-arc'}),false);
    for(const reason of ['reset','disposing','receiving']){
      assert.ok(owner.start(p,{synthetic:true,variation:'bell-join',effects:'neon-tide',count:2,seed:'same'}));
      const stage=office.children[0];assert.equal(office.children[1],fixture);
      const bell=stage.children.find(n=>n.attrs['data-dance-bell']);
      for(const beat of [11.2,12.4,15]){
        owner.step(playback(beat,{genre:'k-pop'}),{eligible:true,automatic:false});
        assert.equal(stage.children.at(-1).attrs['data-performance-effects-front'],'neon-tide');
      }
      assert.equal(stage.children.filter(n=>'data-dance-slot' in n.attrs).length,2);
      assert.equal(bell.attrs.display,'inline');
      owner.cancel(reason);assert.deepEqual(office.children,[fixture]);
      assert.equal(owner.snapshot().bell,null);assert.equal(owner.snapshot().effects,null);
    }
  }finally{if(original===undefined)delete globalThis.document;else globalThis.document=original;}
});
