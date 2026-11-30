import test from 'node:test';
import assert from 'node:assert/strict';
import {createRocketPerformance,ROCKET_MS,LAUNCH_MS,REPORT_MS} from './rocket-performance.mjs';
import {synthesizeCue} from './sound.js';

function fixture(){
 const doc={createElementNS(_ns,tag){return {tag,ownerDocument:doc,parentNode:null,children:[],attrs:{},
  setAttribute(k,v){this.attrs[k]=String(v);},append(n){n.remove();n.parentNode=this;this.children.push(n);},
  remove(){if(this.parentNode){const a=this.parentNode.children;a.splice(a.indexOf(this),1);this.parentNode=null;}}};}};
 const root=()=>doc.createElementNS('','g');
 const scene={storageLayer:root(),propsLayer:root()},left=root(),right=root(),cues=[],cancelled=[];
 const attachments={left:{layer:left,grip:{x:650,y:550,angle:0}},right:{layer:right,grip:{x:880,y:550,angle:0}}};
 const resolveContact=(side,contact)=>({error:0,pose:{[side+'Contact']:contact}});
 const controller=createRocketPerformance({scene,onCue:(name,opts)=>cues.push([name,opts.id]),cancelCues:prefix=>cancelled.push(prefix)});
 const options={id:'test',character:'pixel',start:0,basePose:{},attachments,resolveContact};
 const tick=ms=>{const frame=controller.sample(ms);for(const side of ['left','right'])if(frame.pose[side+'Contact'])attachments[side].grip=frame.pose[side+'Contact'];controller.updateContacts(attachments);return frame;};
 const nodes=()=>[...scene.storageLayer.children,...scene.propsLayer.children,...left.children,...right.children];
 return {controller,options,tick,cues,cancelled,nodes,scene,left,right,attachments};
}
test('single decorative rocket moves from both hand layers into the effects layer and returns cleanly',()=>{
 const f=fixture();assert.ok(f.controller.begin(f.options));assert.equal(f.controller.begin(f.options),false);
 f.tick(1450);f.tick(1500);assert.equal(f.left.children.length,1);assert.equal(f.right.children.length,1);
 assert.deepEqual(f.cues.map(c=>c[0]),['office-lighter']);
 f.tick(LAUNCH_MS-16);assert.equal(f.controller.snapshot().launched,false);
 f.tick(LAUNCH_MS);f.tick(LAUNCH_MS+16);
 assert.equal(f.right.children.length,0);assert.equal(f.controller.snapshot().launched,true);
 assert.deepEqual(f.cues.map(c=>c[0]),['office-lighter','fireworks']);
 f.tick(REPORT_MS);assert.equal(f.controller.snapshot().reported,true);
 f.tick(ROCKET_MS);assert.equal(f.controller.snapshot(),null);assert.equal(f.nodes().length,0);
 assert.deepEqual(f.cancelled,['rocket-test-']);
});
test('cancel, bad attachments, failed reach and missed launch do not replay a cue',()=>{
 const f=fixture();
 assert.equal(f.controller.begin({...f.options,resolveContact:()=>({error:99,pose:{}})}),false);
 assert.equal(f.nodes().length,0);
 assert.ok(f.controller.begin(f.options));f.tick(1500);f.controller.cancel();f.tick(LAUNCH_MS);
 assert.equal(f.nodes().length,0);assert.deepEqual(f.cues.map(c=>c[0]),['office-lighter']);
 assert.ok(f.controller.begin(f.options));f.tick(REPORT_MS);assert.equal(f.cues.length,1);
 f.attachments.right.grip.x=NaN;f.controller.updateContacts(f.attachments);
 assert.equal(f.controller.snapshot(),null);assert.equal(f.nodes().length,0);
});
test('whistle and report have a distinct loud transient and rapidly decaying tail on every take',()=>{
 for(let variant=0;variant<4;variant++){
  const {samples,sampleRate:r}=synthesizeCue('fireworks',{variant});
  const peak=(a,b)=>Math.max(...samples.slice(a*r,b*r).map(Math.abs));
  assert.ok(peak(.5,.55)>2*peak(.1,.4));
  assert.ok(peak(.6,.8)<peak(.5,.55)/5);
 }
});
