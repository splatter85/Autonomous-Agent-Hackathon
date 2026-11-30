import test from 'node:test';
import assert from 'node:assert/strict';
import {COLLEAGUE_DESIGNS,colleagueFeet,mountColleague} from './background-colleagues.mjs';

test('three original chassis preserve the two travel modes and four birthday stations',()=>{
  assert.deepEqual(COLLEAGUE_DESIGNS,['lark','spool','pip']);
  class Element {
    constructor(name){this.name=name;this.attrs={};this.children=[];}
    append(el){this.children.push(el);}
    setAttribute(key,value){this.attrs[key]=String(value);}
  }
  const originalDocument=globalThis.document;
  globalThis.document={createElementNS:(_,tag)=>new Element(tag)};
  try{
    const stage=new Element('g');
    const actors=['lark','spool','pip','spool'].map((name,i)=>mountColleague(stage,name,{service:i===3}));
    assert.deepEqual(actors.map(a=>a.g.attrs['data-office-extra']),['walking','rolling','walking','rolling']);
    assert.deepEqual(actors.map(a=>a.g.attrs['data-colleague-build']),['standard','standard','standard','service']);
    const flatten=node=>[node,...node.children.flatMap(flatten)];
    const ids=flatten(stage).map(n=>n.attrs.id).filter(Boolean);
    assert.equal(new Set(ids).size,ids.length);
    for(const a of actors){
      a.arm('right',{x:34,y:-100},'cup',1);
      const nodes=flatten(a.g),grip=nodes.find(n=>n.attrs['data-colleague-grip']==='right');
      const cup=flatten(grip).find(n=>n.attrs['data-colleague-cup']);
      assert.equal(grip.attrs.transform,'translate(34 -100)');
      assert.equal(cup.attrs.display,'inline');
      a.arm('right',{x:43,y:-105},'wave');
      assert.equal(cup.attrs.display,'none');
      assert.equal(grip.attrs['data-grip-mode'],'wave');
      for(const side of ['left','right']){
        const rest=a.restHand(side),expected={...rest};
        rest.x+=100;
        assert.deepEqual(a.restHand(side),expected);
        a.arm(side);
        const hand=nodes.find(n=>n.attrs['data-colleague-grip']===side);
        assert.equal(hand.attrs.transform,'translate('+expected.x+' '+expected.y+')');
      }
      assert.equal(nodes.filter(n=>n.attrs['data-colleague-support']).length,2);
    }
  }finally{if(originalDocument===undefined)delete globalThis.document;else globalThis.document=originalDocument;}
});

for(const design of ['lark','pip'])test(design+' alternates planted stances in both directions and settles both soles',()=>{
  const scale=.69;
  for(const [from,to] of [[180,515],[515,1356],[430,285],[1125,965]]){
    let last=null,moving=0,stance=0;
    for(let i=0;i<=2000;i++){
      const x=from+(to-from)*i/2000,feet=colleagueFeet(design,x,from,to,scale);
      assert.ok(feet.some(f=>f.planted && Math.abs(f.y)<1e-8));
      for(const [j,foot] of feet.entries()){
        assert.ok(Number.isFinite(foot.x)&&foot.y<=0);
        const world=x+scale*foot.x;
        if(last?.[j].planted && foot.planted){assert.ok(Math.abs(world-last[j].world)<.001);stance++;}
        if(!foot.planted && foot.y<-.5)moving++;
      }
      last=feet.map(f=>({planted:f.planted,world:x+scale*f.x}));
      if(i===0||i===2000){assert.ok(feet.every(f=>f.planted));assert.deepEqual(feet.map(f=>f.x),colleagueFeet(design,x,x,x,scale).map(f=>f.x));}
    }
    assert.ok(moving>1000 && stance>1000);
  }
});

test('dance cuts keep the same mechanical elbow branch through every authored shoulder turn',async()=>{
  const {PERFORMANCE_ROUTINES,makePerformanceScore,samplePerformanceScore}=await import('./music-performance.mjs');
  class Element{
    constructor(){this.attrs={};this.children=[];}
    append(n){this.children.push(n);}
    setAttribute(k,v){this.attrs[k]=String(v);}
  }
  const original=globalThis.document;
  globalThis.document={createElementNS:()=>new Element()};
  try{
    const rig=mountColleague(new Element(),'lark');
    const flatten=e=>[e,...e.children.flatMap(flatten)];
    const arms=flatten(rig.g).filter(n=>Object.hasOwn(n.attrs,'data-colleague-arm'));
    assert.equal(arms.length,2);
    for(const [genre,ids] of Object.entries(PERFORMANCE_ROUTINES))for(const routineId of ids){
      const plan=makePerformanceScore(genre,{routineId,count:4,entrance:'split',formation:'line'},()=>.31);
      const dancer=plan.actors.find(a=>a.design==='lark').slot;
      let last=null;
      for(let b=8;b<=plan.totalBeats-6;b+=1/80){
        rig.dance(samplePerformanceScore(plan,b).actors[dancer]);
        const elbows=arms.map(a=>a.children[0].attrs.d.split('L')[1].split(' ').map(Number));
        if(last)elbows.forEach(([x,y],i)=>{
          assert.ok(Math.hypot(x-last[i][0],y-last[i][1])<10,routineId+' elbow snapped at '+b);
        });
        last=elbows;
      }
    }
  }finally{if(original===undefined)delete globalThis.document;else globalThis.document=original;}
});
