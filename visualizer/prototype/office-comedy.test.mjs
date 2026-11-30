import test from 'node:test';
import assert from 'node:assert/strict';
import {CART_STORY,CART_STORY_DURATION,DUCK_STORY,cartComedyFrame,duckComedyFrame} from './office-comedy.mjs';
import {pixelContact} from './motion.js';
import {createDeskProps} from './desk-props.mjs';
import {mountOfficeVehicle} from './office-vehicles.mjs';
import {createLifePolicy} from './living-workshop.mjs';

const cast=['pixel','nexus','atlas','aureus'];

class Layer {
  constructor() {
    this.ownerDocument={createElementNS:()=>new Layer()};
    this.children=[];
    this.attrs={};
  }
  setAttribute(key,value) { this.attrs[key]=String(value); }
  appendChild(child) { this.append(child); }
  append(child) { child.remove(); this.children.push(child); child.parentNode=this; }
  insertBefore(child,reference) {
    child.remove(); this.children.splice(this.children.indexOf(reference),0,child); child.parentNode=this;
  }
  get nextSibling() {
    if(!this.parentNode)return null;
    return this.parentNode.children[this.parentNode.children.indexOf(this)+1]??null;
  }
  remove() {
    if(this.parentNode)this.parentNode.children=this.parentNode.children.filter(child=>child!==this);
    this.parentNode=null;
  }
}

function createDuck(character,variant) {
  const scene={deskPropsLayer:new Layer(),storageLayer:new Layer()};
  const gripLayer=new Layer(),cues=[];
  const desk=createDeskProps({scene,onCue:(name,options)=>cues.push({name,...options})});
  assert.ok(desk.begin(DUCK_STORY,0,{id:'story',character,variant}));
  const duck=scene.storageLayer.children[1];
  function render(time,base={}) {
    const pose=desk.sample(time,base);
    const grip=pixelContact({...base,...pose},'right');
    desk.updateContact(grip,gripLayer);
    return {task:desk.snapshot(),pose,grip};
  }
  return {scene,gripLayer,desk,duck,cues,render};
}

test('the duck only squeezes in hand, then visibly pauses and checks the room before clean rest',()=>{
  for(const character of cast)for(const variant of [0,1]){
    const {scene,gripLayer,duck,cues,render}=createDuck(character,variant);
    const stages=new Set();
    const first=4110+280*variant;
    let before,seenPayoff=false;
    const originalShape=duck.children[0].children[0].attrs.d;
    const head=originalShape.split(' Q-1 -3')[0];
    for(let now=0;now<11100;now+=10){
      const {task,grip}=render(now);
      stages.add(task.stage);
      assert.equal(task.variant,variant);
      assert.equal(task.canInteract,false);
      if(task.owner==='hand'){
        assert.equal(duck.parentNode,gripLayer);
        assert.deepEqual(task.position,{x:grip.x,y:grip.y});
      }
      if(now===first-240)before={...task.position};
      if(now===first){
        assert.deepEqual(task.position,before);
        assert.equal(task.stage,'squeeze');
        assert.notEqual(duck.children[0].children[0].attrs.d,originalShape);
        assert.ok(duck.children[0].children[0].attrs.d.startsWith(head));
        assert.equal(cues.at(-1).id,'story-squeak-1');
        render(now);
        assert.equal(cues.filter(cue=>cue.name===DUCK_STORY).length,1);
      }
      if(task.payoff)seenPayoff=true;
    }
    for(const stage of ['storage-reach','grasp','lift','prepare','squeeze','listen','check-room','reconsider','compose','put-away','empty-hand','rest'])
      assert.ok(stages.has(stage),character+' missing '+stage);
    assert.ok(seenPayoff);
    assert.equal(cues.filter(cue=>cue.name===DUCK_STORY).length,character==='pixel'?2:1);
    assert.ok(cues.every(cue=>cue.decorative===true));
    assert.equal(render(11100).task,null);
    assert.equal(scene.storageLayer.children.length+scene.deskPropsLayer.children.length+gripLayer.children.length,0);
  }
});

test('cast reactions diverge and duck interruptions release the appearance and suppress later sound',()=>{
  assert.deepEqual(cast.map(character=>duckComedyFrame(5220,character,0).pose.gazeX<.1),[true,true,true,true]);
  assert.equal(duckComedyFrame(5220,'atlas',0).pose.tilt,0);
  assert.ok(duckComedyFrame(6430,'nexus',0).wrist<0);
  assert.ok(duckComedyFrame(6430,'aureus',0).pressure<.4);
  for(const character of cast)for(const start of [1700,2500,3830,4110,4380,5020,6210,7500,8900]){
    const {scene,gripLayer,cues,desk,render}=createDuck(character,0);
    for(let now=0;now<start;now+=20)render(now);
    render(start);
    const count=cues.length;
    assert.ok(desk.interrupt(start));
    for(let dt=0;dt<=650;dt+=10){
      const {task,pose}=render(start+dt,{rightShoulder:8,gazeX:.1});
      if(!task)break;
      assert.equal(task.interrupted,true);
      assert.equal('gazeX' in pose,false);
    }
    assert.equal(desk.snapshot(),null);
    assert.equal(cues.length,count);
    assert.equal(scene.storageLayer.children.length+scene.deskPropsLayer.children.length+gripLayer.children.length,0);
  }
  const skipped=createDuck('nexus',0);
  assert.equal(skipped.render(5350).task.payoff,false);
  assert.equal(skipped.cues.some(cue=>cue.name===DUCK_STORY),false);
});

test('cart variants stop, reverse their signed wheels and visually re-seat before exit',()=>{
  for(const variant of [0,1]){
    const frames=Array.from({length:1001},(_,i)=>cartComedyFrame(i/1000,variant,'pixel'));
    assert.equal(frames[0].x,-70);
    assert.equal(frames.at(-1).x,1610);
    assert.equal(new Set(frames.filter(f=>f.phase==='stop').map(f=>f.x)).size,1);
    assert.ok(frames.filter(f=>f.phase==='stop').length>=110);
    const reversed=frames.filter(f=>f.phase==='reverse');
    assert.ok(reversed[0].x-reversed.at(-1).x>30);
    assert.ok(reversed.every((f,i)=>f.visible&&(i===0||f.wheel<=reversed[i-1].wheel)));
    assert.ok(frames.every((f,i)=>i===0||Math.abs(f.x-frames[i-1].x)<6));
    assert.equal(frames[665].x,515);
    assert.equal(frames[665].payoff,true);
    assert.ok(reversed.some(f=>f.pose.gazeX<-.35));
  }
});

test('cart occurrence uses rendered setup and reversal, one chime, and existing bounded egress',()=>{
  for(const variant of [0,1]){
    const rear=new Layer(),egress=new Layer(),cues=[];
    const actor=mountOfficeVehicle(rear,CART_STORY,{onCue:(name,options)=>cues.push({name,...options})});
    const context={character:'atlas',pose:{}};
    const task={id:'story',variant,progress:0};
    const frameAt=progress=>actor.sample({...task,progress},context);
    assert.equal(frameAt(.66).payoff,false);
    const stages=new Set();
    for(let i=0;i<=690;i++){
      const frame=frameAt(i/1000);
      stages.add(frame.phase);
    }
    assert.ok(stages.has('stop')&&stages.has('reverse')&&stages.has('settle'));
    assert.equal(frameAt(.69).payoff,true);
    frameAt(.40);frameAt(.42);
    assert.equal(cues.filter(cue=>cue.name==='cart-chime').length,1);
    assert.ok(actor.needsCancel());
    const retirement=actor.retire(egress,1000);
    assert.equal(rear.children.length,0);
    assert.equal(egress.children.length,1);
    assert.equal(retirement.sample(3100),false);
    assert.equal(egress.children.length,0);
  }
});

test('cart story uses the existing one-occurrence policy and cannot survive unsafe contexts',()=>{
  const safe={enabled:true,automatic:false,handsFree:true,fresh:true,room:'bright',character:'pixel',scope:'fixture'};
  for(const block of [{busy:true},{handsFree:false},{fresh:false},{reduced:true},{hidden:true},{paused:true},{stopped:true},{room:'study'},{scope:'other'}]){
    const policy=createLifePolicy();
    policy.step(0,safe);
    assert.ok(policy.request(CART_STORY,'c',{variant:1,preview:true}));
    const active=policy.step(1,safe).background;
    assert.equal(active.kind,CART_STORY);
    assert.equal(active.variant,1);
    assert.ok(active.preview);
    assert.equal(policy.step(1+.65*CART_STORY_DURATION,safe).background.id,'c');
    assert.equal(policy.step(2+.65*CART_STORY_DURATION,{...safe,...block}).background,null);
  }
});
