import test from 'node:test';
import assert from 'node:assert/strict';
import {createDeskPopPerformance,DESK_POP_VARIANTS,DESK_POP_FLOOR_MS} from './desk-pop-shot.mjs';

function fixture(onShot){
  let valid=true,painted=true;
  const doc={hidden:false,defaultView:{getComputedStyle:n=>({display:n.getAttribute('display')??'inline',
    opacity:n.getAttribute('opacity')??'1',visibility:n.hidden?'hidden':'visible'})},createElementNS(_ns,tag){
    return {tag,ownerDocument:doc,parentNode:null,children:[],attrs:new Map(),
      get parentElement(){return this.parentNode;},get isConnected(){return svg.contains(this);},
      append(n){n.remove();this.children.push(n);n.parentNode=this;},
      remove(){if(this.parentNode){const a=this.parentNode.children;a.splice(a.indexOf(this),1);this.parentNode=null;}},
      getAttribute(k){return this.attrs.get(k)??null;},setAttribute(k,v){this.attrs.set(k,String(v));},
      getCTM(){return valid?{a:1,b:0,c:0,d:1,e:923,f:355}:null;},
      getBoundingClientRect(){return {width:painted?10:0,height:painted?20:0};}};
  }};
  const el=()=>doc.createElementNS('','g'),svg=el();
  svg.getCTM=()=>({inverse:()=>({multiply:m=>m})});
  svg.contains=n=>{for(let p=n;p;p=p.parentNode)if(p===svg)return true;return false;};
  const storageLayer=el(),propsLayer=el(),leftLayer=el(),rightLayer=el();for(const n of [storageLayer,propsLayer,leftLayer,rightLayer])svg.append(n);
  const a={left:{layer:leftLayer,grip:{x:649,y:565,angle:0}},right:{layer:rightLayer,grip:{x:890,y:565,angle:0}}};
  const shots=[],cues=[],cancelled=[];
  const owner=createDeskPopPerformance({svg,scene:{storageLayer,propsLayer,armLayer:svg},onShot:e=>{shots.push(e);onShot?.(owner);},
    onCue:(name,options)=>cues.push([name,options]),cancelCues:id=>cancelled.push(id)});
  const solve=(side,contact)=>({error:0,pose:{[side+'Contact']:contact}});
  const begin=(id='case',opts={})=>owner.begin({character:'nexus',room:'bright',id,start:100,preview:false,attachments:a,resolveContact:solve,...opts});
  function tick(elapsed,repeat=1){
    const result=owner.sample(100+elapsed);
    if(result.pose.rightContact){a.right.grip=result.pose.rightContact;a.left.grip=result.pose.leftContact;}
    for(let n=0;n<repeat;n++)owner.updateContacts(a);
    return owner.snapshot();
  }
  return {owner,svg,a,begin,tick,shots,cues,cancelled,propsLayer,storageLayer,leftLayer,rightLayer,
    setValid:v=>valid=v,setPainted:v=>painted=v};
}

test('one painted event owns count, two distinct observed sound contacts and finite art',()=>{
  const f=fixture();assert.ok(f.begin());assert.equal(f.begin('other'),false);
  assert.equal(f.tick(1849).fired,false);f.owner.sample(1950);assert.equal(f.shots.length,0,'pre-compose cannot count');
  const shot=f.tick(1850,4);assert.equal(shot.fired,true);assert.equal(shot.flashOpacity,1);assert.equal(shot.shotTime,1950);
  assert.equal(shot.shotAge,0);assert.equal(shot.impact,false);assert.equal(shot.casing.visible,true);
  assert.deepEqual(f.shots.map(e=>[e.id,e.time,e.preview]),[['case',1950,false]]);
  assert.deepEqual(f.cues.map(c=>c[0]),['desk-pop']);
  const release=f.tick(1937),r={...f.a.right.grip},l={...f.a.left.grip};assert.ok(release.casing.visible);
  assert.ok(release.casing.x>shot.casing.x&&release.casing.y<shot.casing.y&&release.casing.angle>shot.casing.angle);
  assert.ok(f.tick(1978,3).impact);assert.equal(f.tick(1700).elapsedMs,1978);
  const recover=f.tick(2300);assert.equal(recover.flashOpacity,0);
  assert.ok(Math.hypot(f.a.right.grip.x-r.x,f.a.right.grip.y-r.y)>8);
  assert.ok(Math.hypot(f.a.left.grip.x-l.x,f.a.left.grip.y-l.y)>6);
  assert.deepEqual(f.cues.map(c=>c[0]),['desk-pop','desk-pop-impact']);
  assert.ok(f.cues.every(c=>c[1].id.startsWith('desk-pop-case-')&&c[1].decorative));
  assert.equal(f.tick(2900).casing.visible,false);assert.equal(f.tick(4000),null);
  assert.deepEqual(f.cancelled,['desk-pop-case-']);assert.equal(f.propsLayer.children.length+f.rightLayer.children.length,0);
  assert.equal(f.svg.children.length,4,'the independently mounted casing is retired too');
  f.owner.dispose();assert.equal(f.begin('after-dispose'),false);
});

test('invalid transforms, unpainted shapes and hidden ancestors cannot post a score until a visible pose',()=>{
  const f=fixture();f.begin();f.setValid(false);assert.equal(f.tick(1850).fired,false);
  f.setValid(true);f.setPainted(false);assert.equal(f.tick(1900).fired,false);
  f.setPainted(true);f.rightLayer.hidden=true;assert.equal(f.tick(1950).fired,false);
  f.rightLayer.hidden=false;const actual=f.tick(2111,3);assert.equal(actual.shotElapsedMs,2111);assert.equal(actual.flashOpacity,1);
  assert.equal(f.tick(2200).impact,false);
  assert.equal(f.tick(2300).impact,true);assert.equal(f.shots.length,1);
  f.owner.cancel();assert.equal(f.tick(3000),null);assert.equal(f.propsLayer.children.length+f.rightLayer.children.length,0);
});
test('an expired hold or cancelled episode cannot collect a retroactive witness or cue',()=>{
  const f=fixture();f.begin();f.tick(240);assert.equal(f.tick(3100).fired,false);
  assert.equal(f.tick(4100),null);assert.equal(f.shots.length+f.cues.length,0);
  assert.ok(f.begin('new'));f.tick(260);f.owner.cancel();assert.equal(f.tick(1870),null);
  assert.equal(f.shots.length+f.cues.length,0);
});
test('an interrupted captured shot never starts a voice after its occurrence was retired',()=>{
  const f=fixture(owner=>owner.cancel());f.begin();f.tick(1850);
  assert.equal(f.shots.length,1);assert.equal(f.cues.length,0);
  assert.deepEqual(f.cancelled,['desk-pop-case-']);assert.equal(f.tick(2000),null);
});
test('late frames only animate remaining dust and never backfill an elapsed trim sound',()=>{
  const f=fixture();f.begin();f.tick(1850);assert.ok(f.tick(2400,3).impact);
  assert.deepEqual(f.cues.map(c=>c[0]),['desk-pop']);f.owner.cancel();
});
test('the draw-only casing yields one floor cue, synchronized after the visible drop',()=>{
  const f=fixture();assert.ok(f.begin());const fire=f.tick(1850);
  assert.ok(f.tick(1850+200).casing.visible);
  const contact=1850+DESK_POP_FLOOR_MS;
  assert.ok(!f.cues.some(([name])=>name==='desk-pop-casing'));
  assert.equal(f.tick(contact,4).casing.visible,false);
  const [[,cue]]=f.cues.filter(([name])=>name==='desk-pop-casing');
  assert.deepEqual([cue.id,cue.follows,cue.decorative],['desk-pop-case-floor','desk-pop-case-flash',true]);
  assert.ok(cue.x>fire.casing.x);
  f.tick(contact+80,4);assert.equal(f.cues.filter(c=>c[0]==='desk-pop-casing').length,1);
  const missed=fixture();assert.ok(missed.begin());missed.tick(1850);missed.tick(contact+200);missed.tick(contact+240);
  assert.ok(!missed.cues.some(c=>c[0]==='desk-pop-casing'),'skipped frames never replay an elapsed floor cue');
  const stopped=fixture();assert.ok(stopped.begin());stopped.tick(1850);stopped.owner.cancel();stopped.tick(contact);
  assert.ok(!stopped.cues.some(c=>c[0]==='desk-pop-casing'),'cancellation does not post a floor cue');
});
test('muzzle smoke follows the witnessed shot and dissipates without surviving cancellation',()=>{
  const f=fixture();f.begin();f.tick(1849);
  const group=f.propsLayer.children[0],smoke=group.children.find(n=>n.getAttribute('data-desk-pop-smoke')!==null);
  assert.equal(smoke.getAttribute('display'),'none');
  f.tick(1850);
  f.tick(2050);assert.equal(smoke.getAttribute('display'),'inline');
  assert.equal(smoke.getAttribute('transform'),'translate(923 355)');
  assert.ok(smoke.children.some(n=>Number(n.getAttribute('opacity'))>0));
  f.tick(3000);assert.equal(smoke.getAttribute('display'),'none');
  f.owner.cancel();assert.equal(f.propsLayer.children.length,0);
});
test('variants are fixed per occurrence and both grips must be reachable before admission',()=>{
  const hands=[];
  for(let v=0;v<DESK_POP_VARIANTS;v++){
    const f=fixture();assert.equal(f.begin('invalid',{resolveContact:()=>({error:12,pose:{}})}),false);
    assert.equal(f.propsLayer.children.length+f.storageLayer.children.length,0);
    assert.ok(f.begin('selected',{variant:v}));const before=f.tick(1500);hands.push(f.a.right.grip.x);
    assert.equal(before.variant,v);assert.equal(f.tick(2110).variant,v);f.owner.dispose();
  }
  assert.equal(new Set(hands).size,DESK_POP_VARIANTS);
});
