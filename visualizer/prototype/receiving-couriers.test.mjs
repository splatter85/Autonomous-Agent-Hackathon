import test from 'node:test';
import assert from 'node:assert/strict';
import {BACKGROUND_COLLEAGUE_SCALE} from './background-colleagues.mjs';
import {COURIER_VARIANTS,COURIER_GEOMETRY,chooseCourier,courierFrame,mountCourier} from './receiving-couriers.mjs';

const frame=(courier,variant,progress,options={})=>courierFrame({courier,variant,progress,...options});
const samePoint=(a,b,eps=1e-8)=>Math.hypot(a.x-b.x,a.y-b.y)<eps;

test('all twelve performances have one roller handoff and bounded, continuous scene travel',()=>{
  for(const [courier,variants] of Object.entries(COURIER_VARIANTS))for(const variant of Object.keys(variants)){
    let previous,previousOwner,owners=[];
    for(let k=0;k<=1600;k++){
      const f=frame(courier,variant,k/1600);
      if(f.paper.owner!==previousOwner)owners.push(f.paper.owner);
      previousOwner=f.paper.owner;
      if(f.paper.owner==='courier'){
        assert.ok(f.hands.some(h=>h.pinch));
        assert.ok(f.hands[0].pinch&&samePoint(f.hands[0],f.paper.farGrip));
        if(f.hands[1].pinch)assert.ok(samePoint(f.hands[1],f.paper.nearGrip,.40));
      }else assert.ok(f.hands.every(h=>!h.pinch));
      if(f.contact){assert.deepEqual(f.paper.tip,{x:167,y:495});assert.equal(f.paper.angle,0);}
      if(f.gripped)assert.ok(f.progress>=.58);
      if(previous){
        assert.ok(Math.abs(previous.body.hip.x-f.body.hip.x)<1.5);
        assert.ok(Math.hypot(f.paper.tip.x-previous.paper.tip.x,f.paper.tip.y-previous.paper.tip.y)<1.6);
        for(const [index,foot] of f.feet.entries()){
          if(foot.planted&&previous.feet[index].planted)assert.ok(samePoint(foot,previous.feet[index]));
          assert.ok(foot.y<=COURIER_GEOMETRY.groundY);
        }
        for(const [i,hand] of f.hands.entries())assert.ok(Math.hypot(hand.x-previous.hands[i].x,hand.y-previous.hands[i].y)<4,courier+' '+variant+' @'+k);
        assert.ok(f.stepIndex>=previous.stepIndex);
      }
      assert.ok(f.feet.some(foot=>foot.planted));
      previous=f;
    }
    assert.deepEqual(owners,['courier','rollers','intake']);
    assert.equal(previous.body.hip.x,COURIER_GEOMETRY.entryX);assert.equal(previous.visible,false);
    assert.equal(previous.paper.visible,false);
  }
});

test('forced performances have their own visible motions and the normal receipt endpoint',()=>{
  const sample=(who,p,v='funny-a')=>frame(who,v,p);
  assert.ok(sample('bolt',.39).paper.angle<sample('bolt',.39,'normal').paper.angle-14);
  const taps=[.653,.679,.707].map(t=>sample('bolt',t,'funny-b').hands[1].y);
  assert.ok(taps[0]>taps[1]+5&&taps[2]>taps[1]+5);
  for(const t of [.653,.707]){
    const {hands,body}=sample('bolt',t,'funny-b');
    assert.ok(Math.abs(hands[1].x-143)<1);
    assert.ok(Math.hypot(hands[1].x-body.shoulders[1].x,hands[1].y-body.shoulders[1].y)<46);
  }
  const angles=[.34,.39,.435].map(t=>sample('reginald',t).paper.angle);
  assert.ok(Math.max(...angles)-Math.min(...angles)>10);
  assert.ok(sample('reginald',.385,'funny-b').cloth);
  assert.equal(sample('reginald',.495,'funny-b').cloth,false);
  assert.ok(sample('reginald',.385,'funny-b').hands[1].x>151);
  assert.ok(sample('tank',.32).body.hip.y>sample('tank',.32,'normal').body.hip.y+5);
  assert.ok(sample('tank',.47,'funny-b').hands[1].delicate>.95);
  assert.ok(!sample('zip',.205).hands[1].pinch&&sample('zip',.255).hands[1].pinch);
  assert.ok(sample('zip',.372,'funny-b').body.hip.x<55);
  assert.ok(sample('zip',.475,'funny-b').body.hip.x>80);
  assert.equal(sample('zip',.47,'funny-b').paper.owner,'courier');
  for(const c of Object.keys(COURIER_VARIANTS)){
    const pivot=frame(c,'normal',.741);
    assert.ok(pivot.body.shoulders[1].x-pivot.body.shoulders[0].x>12);
    assert.ok(pivot.feet.every(foot=>foot.planted));assert.equal(pivot.paper.visible,false);
  }
});

test('seeded local selection exposes all variants and respects immediate repeats and suppression',()=>{
  const counts={normal:0,'funny-a':0,'funny-b':0},names=new Set();
  for(let seed=0;seed<2000;seed++){
    const a=chooseCourier({seed}),b=chooseCourier({seed});
    assert.deepEqual(a,b);counts[a.variant]++;names.add(a.courier);
    assert.notEqual(a.courier,chooseCourier({seed,previous:a}).courier);
    assert.equal(chooseCourier({seed,allowComedy:false}).variant,'normal');
    assert.equal(chooseCourier({seed,weights:[0,0,1]}).variant,'funny-b');
  }
  assert.equal(names.size,4);assert.ok(counts.normal>1500&&counts.normal<1700);
  assert.ok(counts['funny-a']>150&&counts['funny-b']>150);
});

test('reduced motion suppresses travel, gags and foot cues while preserving physical grip and consumption',()=>{
  for(const c of Object.keys(COURIER_VARIANTS))for(const p of [.12,.21,.37,.59,.64,.72,.9,1]){
    const f=frame(c,'funny-b',p,{reducedMotion:true});
    assert.equal(f.variant,'normal');assert.equal(f.body.hip.x,87);
    assert.equal(f.stepIndex,0);assert.equal(f.beat,'steady');
    assert.equal(f.paper.owner,p<.62?'courier':p<.71?'rollers':'intake');
  }
});

class TestElement {
  constructor(doc,tag){this.ownerDocument=doc;this.tag=tag;this.children=[];this.attrs={};}
  append(e){e.parent=this;this.children.push(e);}
  setAttribute(k,v){this.attrs[k]=String(v);}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(e=>e!==this);}
  *walk(){yield this;for(const e of this.children)yield* e.walk();}
}
test('the mounted courier keeps one identifiable sheet through seeking, clipping and disposal',()=>{
  const doc={createElementNS:(_,tag)=>new TestElement(doc,tag)};
  const rear=new TestElement(doc,'g'),front=new TestElement(doc,'g');
  for(const c of Object.keys(COURIER_VARIANTS)) {
    const rig=mountCourier({actorLayer:rear,handLayer:front,feederClip:'url(#entry)',courier:c,variant:'funny-b'});
    const nodes=[...front.walk()],paper=nodes.find(e=>e.attrs['data-courier-paper']);
    assert.equal(nodes.filter(e=>e.attrs['data-courier-paper']).length,1);
    assert.equal(paper.parent.attrs['clip-path'],'url(#entry)');
    for(const p of [.4,.6,.65,.72,.2,.9]){const f=rig.sample(p);assert.equal(paper.attrs['data-owner'],f.paper.owner);assert.equal(paper.attrs.display,f.paper.visible?'inline':'none');}
    rig.dispose();assert.equal(rear.children.length,0);assert.equal(front.children.length,0);
  }
});

test('the taller courier cast keeps both floor marks and the delivery lip in world space',()=>{
  const authoredHead={bolt:84,reginald:109,tank:94,zip:73};
  for(const [courier,head] of Object.entries(authoredHead)){
    const f=frame(courier,'normal',.60,{reducedMotion:true});
    assert.equal(f.scale,BACKGROUND_COLLEAGUE_SCALE);
    assert.ok(Math.abs(COURIER_GEOMETRY.groundY-f.body.head.y-head*BACKGROUND_COLLEAGUE_SCALE)<.01,courier);
    assert.deepEqual(f.feet.map(p=>[p.y,p.planted]),[[COURIER_GEOMETRY.groundY-3,true],[COURIER_GEOMETRY.groundY,true]]);
    assert.deepEqual(f.paper.tip,{x:COURIER_GEOMETRY.feederX,y:COURIER_GEOMETRY.feederY});
    assert.ok(samePoint(f.paper.nearGrip,f.hands[1]));
  }
});
