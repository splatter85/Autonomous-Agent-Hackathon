import test from 'node:test';
import assert from 'node:assert/strict';
import {COLLEAGUE_DESIGNS,colleagueFeet,colleagueGait,mountColleague} from './background-colleagues.mjs';

test('the far arm paints behind its own torso and its cup elbow hangs below the socket',()=>{
  class Element{
    constructor(){this.attrs={};this.children=[];}
    append(n){this.children.push(n);}
    setAttribute(k,v){this.attrs[k]=String(v);}
  }
  const old=globalThis.document;
  globalThis.document={createElementNS:()=>new Element()};
  const position=node=>node.attrs.transform.match(/translate\((-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)\)/).slice(1).map(Number);
  try{
    for(const [design,side,sign,x,y] of [['pip','left',-1,52,-63],['spool','right',1,55,-60]]){
      const a=mountColleague(new Element(),design,{farArm:side});
      const body=a.g.children.find(n=>n.attrs['data-colleague-body']);
      const depth=value=>body.children.findIndex(n=>n.attrs['data-colleague-arm-depth']===value);
      const torso=body.children.findIndex(n=>n.attrs['data-colleague-torso']);
      assert.ok(depth('far')<torso&&torso<depth('near'));
      const far=body.children[depth('far')];
      assert.equal(far.attrs['data-colleague-arm'],side);
      const elbowNode=far.children.find(n=>n.attrs['data-colleague-elbow']===side);
      const shoulder=position(far.children.find(n=>n.attrs['data-colleague-shoulder']===side));
      for(let i=0;i<=100;i++){
        const lift=i/100,hand={x:sign*(x-4*lift),y:y-3*lift};
        a.arm(side,hand,'cup',lift);
        const elbow=position(elbowNode);
        assert.ok(elbow[1]>shoulder[1]+15);
        assert.ok(Math.hypot(elbow[0]-shoulder[0],elbow[1]-shoulder[1])<=30);
        assert.ok(Math.hypot(elbow[0]-hand.x+sign*3,elbow[1]-hand.y+1)<=30);
      }
    }
  }finally{if(old===undefined)delete globalThis.document;else globalThis.document=old;}
});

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

for(const design of ['lark','pip'])test(design+' body bobs in phase with each real footfall, never dragging the planted feet',()=>{
  for(const [from,to,scale] of [[180,515,1.242],[965,151,.88],[470,480,1.16],[1110,1110,1.17]]){
    let deepest=0,rest=0;
    for(let i=0;i<=1200;i++){
      const x=from+(to-from)*i/1200,{bob,feet}=colleagueGait(design,x,from,to,scale);
      const swing=feet.find(foot=>!foot.planted);
      if(swing){
        assert.ok(bob<0&&swing.y<0);
        // Keep both outsole corners above the floor even under toe pitch.
        const a=swing.angle*Math.PI/180;
        for(const toe of [-7,13])assert.ok(swing.y+toe*Math.sin(a)+2*Math.cos(a)-2<=1e-8);
        deepest=Math.min(deepest,bob);
      }else{
        assert.equal(bob,0);
        rest++;
      }
    }
    assert.ok(rest>=2);
    if(from!==to)assert.ok(deepest<=-7);
    else assert.equal(deepest,0);
  }
});

test('walker hips track the torso and their real SVG feet ground; wheeled body and rotation are unchanged',()=>{
  class Element{
    constructor(){this.attrs={};this.children=[];}
    append(n){this.children.push(n);}
    setAttribute(k,v){this.attrs[k]=String(v);}
  }
  const old=globalThis.document;
  globalThis.document={createElementNS:()=>new Element()};
  const first=(s,re)=>s.match(re).slice(1).map(Number);
  const translate=/translate\((-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)\)/;
  const start=/^M(-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)/;
  const actorPart=(actor,attribute)=>actor.g.children.find(n=>n.attrs[attribute]);
  try{
    for(const [design,hip,span] of [['lark',47,13],['pip',34,17]]){
      const rig=mountColleague(new Element(),design);
      const body=actorPart(rig,'data-colleague-body');
      const supports=rig.g.children.filter(n=>n.attrs['data-colleague-support']);
      const from=38,to=532;
      for(let i=0;i<=120;i++){
        const x=from+(to-from)*i/120,angle=4,rad=angle*Math.PI/180;
        rig.drive(x,from,to,1.21,angle);
        const [,bob]=first(body.attrs.transform,translate);
        const gait=colleagueGait(design,x,from,to,1.21);
        assert.ok(Math.abs(bob-gait.bob)<.01);
        assert.equal(rig.bodyYOffset(),bob);
        for(const [j,support] of supports.entries()){
          const [footX,footY]=first(support.attrs.transform,translate);
          const [hipFromFootX,hipFromFootY]=first(support.children[0].attrs.d,start);
          const goalX=(j?span:-span)*Math.cos(rad)+hip*Math.sin(rad);
          const goalY=bob+(j?span:-span)*Math.sin(rad)-hip*Math.cos(rad);
          assert.ok(Math.abs(footX+hipFromFootX-goalX)<.02);
          assert.ok(Math.abs(footY+hipFromFootY-goalY)<.02);
          if(gait.feet[j].planted)assert.equal(footY,0);
        }
      }
      assert.equal(rig.bodyYOffset(),0,'Stops settle without a floating chassis');
    }
    const wheel=mountColleague(new Element(),'spool');
    const body=actorPart(wheel,'data-colleague-body');
    wheel.drive(142,0,600,1.29,-3);
    assert.equal(body.attrs.transform,'rotate(-3)');
    assert.equal(wheel.bodyYOffset(),0);
    const supports=wheel.g.children.filter(n=>n.attrs['data-colleague-support']);
    for(const [i,part] of supports.entries()){
      const r=i?14:11,hub=part.children.find(n=>n.attrs['data-colleague-wheel']);
      const [turn]=first(hub.attrs.transform,/rotate\((-?\d+(?:\.\d+)?)\)/);
      assert.ok(Math.abs(turn-142/1.29/r*180/Math.PI)<.01);
    }
  }finally{if(old===undefined)delete globalThis.document;else globalThis.document=old;}
});
