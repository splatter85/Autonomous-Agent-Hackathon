import assert from 'node:assert/strict';
import test from 'node:test';
import {pixelContact,solveContact} from './motion.js';
import {SMOKE_STORY,SMOKE_DURATION_MS,SMOKE_BOOKMARKS,createOfficeStories,smokeExhaleFrame} from './office-stories.mjs';

class Element {
  constructor(doc){this.ownerDocument=doc;this.children=[];this.attrs={};}
  append(node){node.remove();this.children.push(node);node.parentNode=this;}
  remove(){if(this.parentNode){const items=this.parentNode.children;items.splice(items.indexOf(this),1);this.parentNode=null;}}
  setAttribute(k,v){this.attrs[k]=String(v);}
}
const mouths={pixel:[768,407],nexus:[778,225],atlas:[770,521],aureus:[778,285]};
const rootOf=node=>node.children.flatMap(child=>[child,...rootOf(child)]);
function fixture(character,direct=true) {
  const doc={createElementNS:()=>new Element(doc)};
  const root=new Element(doc),scene={};
  for(const key of ['deskPropsLayer','storageLayer','propsLayer','officeLayer']){scene[key]=new Element(doc);root.append(scene[key]);}
  const attachments={mouth:{x:mouths[character][0],y:mouths[character][1]}};
  for(const side of ['left','right']){const layer=new Element(doc);root.append(layer);attachments[side]={grip:pixelContact({},side),layer};}
  const cues=[],cancelled=[],bossFrames=[];
  const controller=createOfficeStories({scene,mountBoss:()=>({set(value){bossFrames.push(value);},remove(){}}),
    onCue:(name,options)=>cues.push({name,...options}),cancelCues:key=>cancelled.push(key)});
  const resolveContact=(side,target,base)=>direct?{pose:{[side+'Contact']:{...target}},contact:target,error:0}:solveContact(side,target,base);
  const options={kind:SMOKE_STORY,id:'visit',start:100,character,basePose:{},attachments,resolveContact};
  function frame(t){
    const state=controller.sample(t+100);
    for(const side of ['left','right'])attachments[side].grip=state.pose[side+'Contact']??pixelContact(state.pose,side);
    controller.updateContacts(attachments);
    return controller.snapshot();
  }
  return {root,scene,attachments,cues,cancelled,bossFrames,controller,options,frame};
}
for(const character of Object.keys(mouths)){
  test(character+' has one registered flame, drag, reprimand and extinguishing contact',()=>{
    const f=fixture(character,character!=='pixel'&&character!=='atlas'),s=f.controller;
    assert.equal(s.begin(f.options),true,'all authored poses are reachable');
    assert.equal(s.begin(f.options),false,'no second ownership');
    const marks=new Map(),times=new Set([...Array.from({length:1225},(_,i)=>i*16),...SMOKE_BOOKMARKS.map(p=>p.ms)]);
    for(const t of [...times].sort((a,b)=>a-b)){
      const snapshot=f.frame(t);
      if(SMOKE_BOOKMARKS.some(p=>p.ms===t))marks.set(t,snapshot);
    }
    assert.equal(marks.get(2300).owners.tray,'desk');
    const light=marks.get(4680);assert.equal(light.lit,true);assert.ok(light.contacts.flameGap<3);
    if(character==='atlas')assert.ok(light.contacts.flameGap<1,'Atlas has margin beyond the threshold');
    assert.deepEqual(light.owners,{tray:'desk',cigarette:'right',lighter:'left'});
    const drag=marks.get(7580);assert.equal(drag.dragged,true);assert.ok(drag.contacts.mouthGap<3);assert.equal(drag.owners.lighter,'storage');
    assert.equal(marks.get(12200).boss,true);assert.equal(marks.get(12200).payoff,true);
    const out=marks.get(15050);assert.equal(out.extinguished,true);assert.equal(out.lit,false);assert.ok(out.contacts.trayGap<3);
    assert.deepEqual(marks.get(18400).owners,{tray:'storage',cigarette:'storage',lighter:'storage'});
    assert.deepEqual(f.cues.map(x=>x.name),['office-lighter','office-drag','office-boss','office-extinguish']);
    assert.equal(f.cues[2].robotId,'bell');assert.equal(new Set(f.cues.map(x=>x.id)).size,4);
    assert.equal(f.frame(SMOKE_DURATION_MS),null);
    assert.deepEqual(rootOf(f.root).filter(n=>n.attrs['data-office-story-part']),[]);
    assert.deepEqual(f.cancelled,['office-story-visit-']);
  });
}
test('interruption retires transferred nodes and cue ownership exactly once at each bookmark',()=>{
  for(const {ms} of SMOKE_BOOKMARKS){
    const f=fixture('nexus');assert.equal(f.controller.begin(f.options),true);
    for(let t=0;t<=ms;t+=16)f.frame(t);
    f.controller.cancel('work');f.controller.cancel('hidden');f.controller.dispose();
    assert.equal(f.controller.snapshot(),null);
    assert.equal(rootOf(f.root).filter(n=>n.attrs['data-office-story-part']).length,0);
    assert.deepEqual(f.cancelled,['office-story-visit-']);
    assert.equal(f.controller.begin(f.options),false);
  }
});
test('unreachable pose admission leaves zero nodes, cues or owners',()=>{
  const f=fixture('pixel');assert.equal(f.controller.begin({...f.options,resolveContact:()=>({error:10,pose:{}})}),false);
  assert.equal(f.controller.snapshot(),null);assert.deepEqual(f.cues,[]);assert.deepEqual(f.cancelled,[]);
});
test('the rendered contact is required before a light, puff or discovery can be reported',()=>{
  const f=fixture('nexus');f.controller.begin(f.options);
  for(let t=0;t<14100;t+=32){f.controller.sample(t+100);f.controller.updateContacts(f.attachments);}
  const state=f.controller.snapshot();
  assert.equal(state.lit,false);assert.equal(state.dragged,false);assert.equal(state.payoff,false);assert.deepEqual(f.cues,[]);
});
test('lit tip smoulders, pauses for the drag, exhales, and clears on interruption',()=>{
  const f=fixture('nexus');f.controller.begin(f.options);
  const part=name=>rootOf(f.root).find(n=>n.attrs['data-office-story-part']===name);
  for(let t=0;t<=6000;t+=16)f.frame(t);
  assert.equal(part('cigarette-smoke').attrs.display,'inline');
  assert.ok(part('cigarette-smoke').children.some(n=>Number(n.attrs.opacity)>0));
  for(let t=6016;t<=7584;t+=16)f.frame(t);
  assert.equal(part('cigarette-smoke').attrs.display,'none');
  for(let t=7600;t<=8624;t+=16)f.frame(t);
  assert.equal(part('smoke').attrs.display,'inline');
  assert.ok(part('smoke').children.filter(n=>Number(n.attrs.opacity)>0).length>=2);
  assert.equal(part('smoke').attrs.transform,'translate(778 225) rotate(0)');
  f.controller.cancel();assert.equal(part('smoke'),undefined);assert.equal(part('cigarette-smoke'),undefined);
});

test('a wide, layered cloud starts at the mouth and dissipates before the boss reprimand',()=>{
  assert.equal(smokeExhaleFrame(8109),null);
  const first=smokeExhaleFrame(8110),clear=smokeExhaleFrame(8620),later=smokeExhaleFrame(9310);
  assert.equal(first.breath,0);
  assert.ok(first.puffs.every(p=>p.opacity===0));
  assert.ok(clear.breath>.7);
  assert.ok(clear.puffs.filter(p=>p.opacity>.32).length>=5);
  assert.ok(clear.puffs.some(p=>p.x<-100&&p.scale>1));
  assert.ok(later.breath<.1);
  assert.equal(smokeExhaleFrame(9560),null);
});

test('the same filter/ember orientation is held from cold through the lit carry and tray contact',()=>{
  const f=fixture('nexus');f.controller.begin(f.options);
  const cigarette=()=>rootOf(f.root).find(n=>n.attrs['data-office-story-part']==='cigarette');
  const readAngle=()=>Number(cigarette().attrs.transform.match(/rotate\(([^)]+)\)$/)[1]);
  const carry=[];
  const rolls=[];
  for(let t=3200;t<=15900;t+=20){
    f.frame(t);
    carry.push(readAngle());
    if(t>=4160&&t<=13180)rolls.push(f.attachments.right.grip.angle);
  }
  assert.equal(new Set(carry).size,1,'cigarette does not turn end over end after lighting');
  assert.equal(new Set(rolls).size,1,'the native wrist holds one roll while the prop is carried and brought to the mouth');
  assert.equal(f.controller.snapshot().extinguished,true);
});

test('Bell finishes turning while stopped and rolls out toward the right edge',()=>{
  const f=fixture('nexus');f.controller.begin(f.options);
  for(const t of [9700,11500,15700,16120,16399,16400,16780,18400,18990]){
    f.frame(t);
  }
  const [arrive,faceWorker,stillStopped,midTurn,turned,release,depart,outer,offscreen]=f.bossFrames;
  assert.equal(arrive.turn,0);assert.ok(arrive.x>faceWorker.x);
  assert.equal(faceWorker.turn,0);assert.equal(stillStopped.x,midTurn.x);
  assert.ok(midTurn.turn>.49&&midTurn.turn<.51);
  assert.ok(turned.turn>.99);
  assert.equal(turned.x,release.x);assert.equal(release.turn,1);
  assert.deepEqual([depart.turn,outer.turn,offscreen.turn],[1,1,1]);
  assert.ok(depart.x>release.x&&outer.x>depart.x&&offscreen.x>1576);
});
